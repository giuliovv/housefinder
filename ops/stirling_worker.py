"""Bounded Ireland worker. Durable reservation prevents retries resetting cooldown."""
import datetime as dt
import dataclasses
import json
import logging
import os

import boto3
from botocore.exceptions import ClientError

from scraper import export, http, keys, price as price_mod
from scraper.agencies import AGENCIES
from scraper.sales_agencies import worker_sales_config

LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)
AGENCY = 'stirlingackroyd'
STATE_KEY = 'inbox/stirling-state.json'
RESULT_KEY = 'inbox/stirling.json'
# The for-sale search runs through the same worker with {"market": "sales"}: its own state, result and listing files, a
# 48h cooldown of its own, and never within 24h of a lettings attempt (so the site sees at most one run a day).
SALES_STATE_KEY = 'inbox/stirling-sales-state.json'
SALES_RESULT_KEY = 'inbox/stirling-sales.json'
SALES_LISTINGS_KEY = 'analytics/sales/listings.json'
SALES_HISTORY_KEY = 'analytics/sales/history.json'
MARKET_GAP = dt.timedelta(hours=24)


def alert(s3, bucket, status, detail, now, market='rent'):
    day = now.date().isoformat()
    name = AGENCY if market == 'rent' else f'{AGENCY}-sales'
    key = f'agency-{status}:{name}:{day}'
    payload = {
        'key': key, 'severity': 'warning' if status == 'blocked' else 'critical',
        'title': f'{name} Lambda {status}', 'detail': detail,
        'created': now.isoformat() + 'Z', 'run_url': '',
    }
    s3.put_object(Bucket=bucket, Key=f'alerts/pending/{key}.json',
                  Body=json.dumps(payload), ContentType='application/json')


def read_json(s3, bucket, key, default=None):
    try:
        obj = s3.get_object(Bucket=bucket, Key=key)
        return json.loads(obj['Body'].read()), obj['ETag']
    except ClientError as exc:
        if exc.response['Error']['Code'] in ('NoSuchKey', '404'):
            return default, None
        raise


def due_at(state, history):
    dates = [state.get('next_attempt_at', '1970-01-01T00:00:00')]
    blocked = history.get('blocked', {}).get(AGENCY)
    if blocked:
        dates.append((dt.datetime.fromisoformat(blocked) + dt.timedelta(days=3)).isoformat())
    for day, agencies in history.get('runs', {}).items():
        if AGENCY in agencies:
            dates.append((dt.datetime.fromisoformat(day) + dt.timedelta(days=2)).isoformat())
    return max(dt.datetime.fromisoformat(value) for value in dates)


def handler(event, context):
    if os.environ.get('AWS_REGION') != 'eu-west-1':
        raise RuntimeError('Stirling worker must run in eu-west-1')
    bucket = os.environ['BUCKET']
    s3 = boto3.client('s3')
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    market = (event or {}).get('market', 'rent')
    if market not in ('rent', 'sales'):
        raise ValueError(f'unknown market: {market}')
    try:
        result = run(s3, bucket, now, context, market) if market == 'sales' else run(s3, bucket, now, context)
        if result['status'] in ('blocked', 'failed'):
            alert(s3, bucket, result['status'],
                  f"Stirling scrape {result['status']} after {result['requests']} requests; "
                  f"next attempt {result['next_attempt_at']}. Check CloudWatch /aws/lambda/houseswipe-stirling-worker.", now, market)
        return result
    except Exception as exc:
        LOG.exception('Stirling worker failed')
        try:
            alert(s3, bucket, 'failed', f'{type(exc).__name__}: {exc}; check CloudWatch /aws/lambda/houseswipe-stirling-worker.', now, market)
        except Exception:
            LOG.exception('Could not publish failure alert')
        raise


def run(s3, bucket, now, context, market='rent'):
    sales = market == 'sales'
    state_key = SALES_STATE_KEY if sales else STATE_KEY
    result_key = SALES_RESULT_KEY if sales else RESULT_KEY
    history, _ = read_json(s3, bucket, 'analytics/history.json')
    if history is None:
        raise RuntimeError('Missing shared history; refusing to reset backoff')
    switch, _ = read_json(s3, bucket, 'killswitch.json', {'disabled': []})
    if AGENCY in switch.get('disabled', []):
        return {'status': 'disabled'}
    state, etag = read_json(s3, bucket, state_key, {})
    if sales:
        sales_history, _ = read_json(s3, bucket, SALES_HISTORY_KEY, {})
        # the block record is shared (one site, one reputation); scrape dates are the sales history's own
        due = due_at(state, {'blocked': history.get('blocked', {}), 'runs': sales_history.get('runs', {})})
    else:
        due = due_at(state, history)
    other, _ = read_json(s3, bucket, STATE_KEY if sales else SALES_STATE_KEY, {})
    if other.get('started_at'):
        due = max(due, dt.datetime.fromisoformat(other['started_at']) + MARKET_GAP)
    if sales and other.get('status') == 'blocked' and other.get('next_attempt_at'):
        due = max(due, dt.datetime.fromisoformat(other['next_attempt_at']))   # a lettings block holds the sales run back too
    if now < due:
        LOG.info('cooldown next_attempt_at=%s', due.isoformat())
        return {'status': 'cooldown', 'next_attempt_at': due.isoformat()}
    reservation = {'started_at': now.isoformat(), 'status': 'running',
                   'next_attempt_at': (now + dt.timedelta(hours=48)).isoformat()}
    try:
        s3.put_object(Bucket=bucket, Key=state_key, Body=json.dumps(reservation),
                      ContentType='application/json',
                      **({'IfMatch': etag} if etag else {'IfNoneMatch': '*'}))
    except ClientError as exc:
        if exc.response['Error']['Code'] in ('PreconditionFailed', 'ConditionalRequestConflict'):
            return {'status': 'already_reserved'}
        raise
    # Persist reservation before network activity: timeout/crash still means 48h cooldown.
    if sales:
        existing, _ = read_json(s3, bucket, SALES_LISTINGS_KEY, [])   # none yet on the first run; details are capped per run anyway
    else:
        existing, _ = read_json(s3, bucket, 'data/listings.json')
    if existing is None:
        raise RuntimeError('Missing listing cache; refusing a full detail crawl')
    known = {keys.listing_key(row): row for row in existing}
    export.BLOCKED.clear()
    export.REQUEST_LOG.clear()
    count = 0
    original = http._request

    def bounded(*args, **kwargs):
        nonlocal count
        if count >= 60 or context.get_remaining_time_in_millis() < 45000:
            raise RuntimeError('Worker request/time budget exhausted')
        count += 1
        LOG.info('request=%d/60 remaining_ms=%d', count, context.get_remaining_time_in_millis())
        return original(*args, **kwargs)

    http._request = bounded
    if sales:
        price_mod.set_market('sales')   # a warm container is reused: restored in the finally below
    try:
        base = worker_sales_config(AGENCY) if sales else AGENCIES[AGENCY]
        cfg = dataclasses.replace(base, delay_seconds=5.0, max_details_per_run=15)
        result = export.scrape_agency(cfg, 800, 45, known)
        status = 'blocked' if AGENCY in export.BLOCKED else ('ok' if result is not None else 'failed')
        if status == 'blocked':
            reservation['next_attempt_at'] = (now + dt.timedelta(days=3)).isoformat()
        if status == 'ok':
            rows, _ = result
            payload = {'scraped_at': now.isoformat(), 'agencies': {
                AGENCY: {'rows': rows, 'truncated': True}}}
            # Always conservative: a capped scan must never mark unseen homes as gone.
            s3.put_object(Bucket=bucket, Key=result_key, Body=json.dumps(payload), ContentType='application/json')
        reservation.update(status=status, requests=count)
        s3.put_object(Bucket=bucket, Key=state_key, Body=json.dumps(reservation), ContentType='application/json')
        LOG.info('finished %s', json.dumps(reservation))
        return reservation
    except Exception:
        reservation.update(status='failed', requests=count)
        s3.put_object(Bucket=bucket, Key=state_key, Body=json.dumps(reservation), ContentType='application/json')
        raise
    finally:
        http._request = original
        price_mod.set_market('rent')

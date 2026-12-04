import datetime as dt
from ops.stirling_worker import due_at


def test_shared_block_survives_new_worker():
    assert due_at({}, {'blocked': {'stirlingackroyd': '2026-10-16'}}) == dt.datetime(2026, 10, 19)


def test_reservation_survives_retry():
    assert due_at({'next_attempt_at': '2026-10-22T12:00:00'}, {}) == dt.datetime(2026, 10, 22, 12)


def test_recent_github_scrape_prevents_duplicate():
    assert due_at({}, {'runs': {'2026-10-18': {'stirlingackroyd': 397}}}) == dt.datetime(2026, 10, 20)


def test_failure_uses_existing_alert_queue(monkeypatch):
    import json
    from ops import stirling_worker

    writes = []
    class S3:
        def put_object(self, **kwargs):
            writes.append(kwargs)
    monkeypatch.setenv('AWS_REGION', 'eu-west-1')
    monkeypatch.setenv('BUCKET', 'test-bucket')
    monkeypatch.setattr(stirling_worker.boto3, 'client', lambda service: S3())
    monkeypatch.setattr(stirling_worker, 'run', lambda *args: {
        'status': 'blocked', 'requests': 10, 'next_attempt_at': '2026-10-22T00:00:00',
    })
    stirling_worker.handler({}, None)
    assert writes[0]['Key'].startswith('alerts/pending/agency-blocked:stirlingackroyd:')
    assert json.loads(writes[0]['Body'])['severity'] == 'warning'


def test_sales_alert_has_its_own_key():
    import json
    from ops import stirling_worker

    writes = []

    class S3:
        def put_object(self, **kwargs):
            writes.append(kwargs)

    stirling_worker.alert(S3(), 'b', 'failed', 'x', dt.datetime(2026, 12, 5), 'sales')
    assert writes[0]['Key'] == 'alerts/pending/agency-failed:stirlingackroyd-sales:2026-12-05.json'
    assert json.loads(writes[0]['Body'])['title'] == 'stirlingackroyd-sales Lambda failed'


def _fake_s3(files, writes):
    from botocore.exceptions import ClientError

    class Body:
        def __init__(self, data):
            self.data = data

        def read(self):
            return self.data

    class S3:
        def get_object(self, Bucket, Key):
            if Key not in files:
                raise ClientError({'Error': {'Code': 'NoSuchKey'}}, 'GetObject')
            import json
            return {'Body': Body(json.dumps(files[Key]).encode()), 'ETag': '"e"'}

        def put_object(self, **kwargs):
            writes.append(kwargs)

    return S3()


class _Ctx:
    def get_remaining_time_in_millis(self):
        return 900000


def test_sales_run_waits_24h_after_a_lettings_attempt():
    from ops import stirling_worker

    now = dt.datetime(2026, 12, 5, 12)
    files = {'analytics/history.json': {}, 'killswitch.json': {'disabled': []},
             'inbox/stirling-state.json': {'started_at': '2026-12-05T00:00:00', 'status': 'ok', 'next_attempt_at': '2026-12-07T00:00:00'}}
    writes = []
    result = stirling_worker.run(_fake_s3(files, writes), 'b', now, _Ctx(), 'sales')
    assert result == {'status': 'cooldown', 'next_attempt_at': '2026-12-06T00:00:00'}
    assert writes == []  # no reservation, no request


def test_lettings_run_waits_24h_after_a_sales_attempt():
    from ops import stirling_worker

    now = dt.datetime(2026, 12, 5, 12)
    files = {'analytics/history.json': {}, 'killswitch.json': {'disabled': []},
             'inbox/stirling-sales-state.json': {'started_at': '2026-12-05T06:00:00', 'status': 'ok', 'next_attempt_at': '2026-12-07T06:00:00'}}
    writes = []
    result = stirling_worker.run(_fake_s3(files, writes), 'b', now, _Ctx())
    assert result['status'] == 'cooldown' and result['next_attempt_at'] == '2026-12-06T06:00:00'


def test_sales_run_is_held_back_by_a_lettings_block():
    from ops import stirling_worker

    now = dt.datetime(2026, 12, 8)
    files = {'analytics/history.json': {}, 'killswitch.json': {'disabled': []},
             'inbox/stirling-state.json': {'started_at': '2026-12-05T00:00:00', 'status': 'blocked', 'next_attempt_at': '2026-12-08T12:00:00'}}
    result = stirling_worker.run(_fake_s3(files, []), 'b', now, _Ctx(), 'sales')
    assert result['status'] == 'cooldown' and result['next_attempt_at'] == '2026-12-08T12:00:00'

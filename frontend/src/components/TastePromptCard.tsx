import { normalizeImageUrl } from "../lib/url";

/**
 * The first "listing" in Browse until there is a good read on someone's taste: it looks like a card in the list but is an
 * invitation to go back and swipe, because without a taste the list below is only sorted by price.
 */
const MIN_LIKES = 3;
const MIN_PASSES = 3;

/**
 * What to tell someone whose matches aren't ready. Rating many photos is not enough: the read needs a few likes AND a few passes
 * (see lib/tasteRead.ts), so someone who has only passed (or only liked) is told what is missing, not to "swipe a few more".
 */
export function promptCopy(rated: number, likes: number, passes: number, loadFailed = false): { text: string; button: string } {
  const photos = `${rated} ${rated === 1 ? "photo" : "photos"}`;
  if (loadFailed && likes >= MIN_LIKES && passes >= MIN_PASSES) {
    // your taste read is fine; what failed is downloading the data used to rank the homes (a flaky connection, usually)
    return { text: "We know your taste, but the data that ranks the homes didn't load. Check your connection and try again. Until then the list is sorted by price.", button: "Try again" };
  }
  if (rated > 0 && likes < MIN_LIKES) {
    return {
      text: `You've rated ${photos} but liked ${likes === 0 ? "none" : `only ${likes}`}. Tap the heart on a few interiors you could live in, so we know what to look for. Until then the list is sorted by price.`,
      button: "Like a few photos",
    };
  }
  if (rated > 0 && passes < MIN_PASSES) {
    return {
      text: `You've rated ${photos} but passed on ${passes === 0 ? "none" : `only ${passes}`}. Pass on a few you don't like too: knowing what to avoid is what sharpens the matches. Until then the list is sorted by price.`,
      button: "Pass on a few photos",
    };
  }
  return {
    text: `${rated === 0 ? "Swipe a few photos" : `You've rated ${photos}. Swipe a few more`} and the homes closest to your taste will move to the top of this list. Until then it is sorted by price.`,
    button: rated === 0 ? "Swipe a few photos" : "Swipe a few more photos",
  };
}

export function TastePromptCard({ rated, likes, passes, photos, loadFailed = false, onSwipe, onRetry }: { rated: number; likes: number; passes: number; photos: string[]; loadFailed?: boolean; onSwipe: () => void; onRetry?: () => void }) {
  const copy = promptCopy(rated, likes, passes, loadFailed);
  const retrying = loadFailed && likes >= MIN_LIKES && passes >= MIN_PASSES && onRetry;
  return (
    <section className="taste-prompt" aria-label="Your matches are not ready yet">
      <div className="taste-prompt__photos" aria-hidden="true">
        {photos.slice(0, 3).map((url) => (
          <img key={url} src={normalizeImageUrl(url) ?? undefined} alt="" referrerPolicy="no-referrer" draggable={false} />
        ))}
        <span className="taste-prompt__tag">Not sorted for you yet</span>
      </div>
      <div className="taste-prompt__body">
        <h2>Your matches aren&rsquo;t ready</h2>
        <p>{copy.text}</p>
        {rated > 0 && <p className="taste-prompt__counts">♥ {likes} liked · ✕ {passes} passed</p>}
        <button type="button" onClick={retrying ? onRetry : onSwipe}>{copy.button}</button>
      </div>
    </section>
  );
}

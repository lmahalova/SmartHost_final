import { Bath, Bed, DoorOpen, Users } from "lucide-react";

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** One row of icon facts (guests, bedrooms, beds, baths), shared by listing cards and comparables. */
export default function Facts({ accommodates, bedrooms, beds, bathrooms }) {
  return (
    <ul className="facts">
      <li><Users className="icon" aria-hidden />{plural(accommodates, "guest")}</li>
      <li><DoorOpen className="icon" aria-hidden />{bedrooms === 0 ? "Studio" : plural(bedrooms, "bedroom")}</li>
      <li><Bed className="icon" aria-hidden />{plural(beds, "bed")}</li>
      <li><Bath className="icon" aria-hidden />{plural(bathrooms, "bath")}</li>
    </ul>
  );
}

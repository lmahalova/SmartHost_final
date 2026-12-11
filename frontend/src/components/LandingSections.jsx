import { ClipboardList, Lightbulb, Sparkles } from "lucide-react";
import ListingArt from "./ui/ListingArt.jsx";

const STEPS = [
  { Icon: ClipboardList, title: "Describe your apartment", text: "City, room type, space and amenities: the details guests compare." },
  { Icon: Sparkles, title: "Get a fair price", text: "A model trained on real Airbnb listings estimates the nightly price." },
  { Icon: Lightbulb, title: "See why", text: "Which details raise or lower the price, and similar places nearby." },
];

/** "How it works": three steps, left to right. */
export function HowItWorks() {
  return (
    <section className="how" aria-labelledby="how-title">
      <h2 id="how-title">How it works</h2>
      <ol className="how-steps">
        {STEPS.map(({ Icon, title, text }, i) => (
          <li key={title}>
            <span className="how-icon" aria-hidden><Icon className="icon" /></span>
            <span className="how-num">Step {i + 1}</span>
            <h3>{title}</h3>
            <p>{text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

// A static example (no API call): a real London estimate from the trained model
// (4 guests, 2 bedrooms, 2 beds, 1 bath, Wifi + Kitchen) and its three largest factors.
const SAMPLE = {
  price: "194 GBP",
  range: ["168 GBP", "220 GBP"],
  factors: [["Bathrooms", "−", 100], ["Bedrooms", "+", 54], ["Hot water", "+", 54]],
};

/** A sample estimate card used as the hero visual. */
export function SampleEstimate() {
  return (
    <figure className="sample card" aria-label="Example of an estimate">
      <ListingArt id="sample-london" propertyType="Entire rental unit" roomType="Entire home/apt" />
      <div className="sample-body">
        <p className="eyebrow">Example · Entire rental unit in London · 4 guests</p>
        <p className="sample-price">{SAMPLE.price} <span>/ night (est.)</span></p>
        <div className="sample-range" aria-hidden><span /></div>
        <p className="muted small">Similar places: {SAMPLE.range[0]} – {SAMPLE.range[1]}</p>
        <ul className="sample-factors">
          {SAMPLE.factors.map(([label, sign, width]) => (
            <li key={label}>
              <span>{label}</span>
              <span className="f-bar"><span className={sign === "+" ? "pos" : "neg"} style={{ width: `${width}%` }} /></span>
              <span className={"f-val " + (sign === "+" ? "pos" : "neg")}>{sign === "+" ? "raises" : "lowers"}</span>
            </li>
          ))}
        </ul>
      </div>
      <figcaption className="sr-only">Sample estimate: {SAMPLE.price} per night for a London apartment</figcaption>
    </figure>
  );
}

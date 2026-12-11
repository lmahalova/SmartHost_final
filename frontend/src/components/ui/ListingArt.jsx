import { BedDouble, Building2, Castle, Home, Hotel, Sofa, Tent, Warehouse } from "lucide-react";

// There are no listing photos, so each listing gets a calm generated illustration:
// the icon follows the property type, the palette is picked from the listing id,
// so the same apartment always looks the same.
const PALETTES = 6;

function iconFor(propertyType = "", roomType = "") {
  const t = `${propertyType} ${roomType}`.toLowerCase();
  if (t.includes("hotel") || t.includes("aparthotel") || t.includes("hostel")) return Hotel;
  if (t.includes("villa") || t.includes("castle")) return Castle;
  if (t.includes("loft")) return Warehouse;
  if (t.includes("tent") || t.includes("camp") || t.includes("yurt")) return Tent;
  if (t.includes("shared room")) return Sofa;
  if (t.includes("private room") || t.includes("room in")) return BedDouble;
  if (t.includes("home") || t.includes("house") || t.includes("cottage") || t.includes("townhouse")) return Home;
  return Building2; // rental units, condos, serviced apartments
}

function paletteFor(id = "") {
  let hash = 0;
  for (const ch of String(id)) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return (hash % PALETTES) + 1;
}

export default function ListingArt({ id, propertyType, roomType, small = false }) {
  const Icon = iconFor(propertyType, roomType);
  return (
    <div className={`art art-${paletteFor(id)}${small ? " small" : ""}`} aria-hidden>
      <Icon className="art-icon" />
    </div>
  );
}

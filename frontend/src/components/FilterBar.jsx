import { Search, X } from "lucide-react";

/** One rounded, booking-site style bar: city, room type and property type. Presentation only. */
export default function FilterBar({ options, city, onCityChange, filters, onFilterChange, onClear }) {
  const active = city || filters.roomType || filters.propertyType;
  return (
    <form className="filter-bar" role="search" aria-label="Filter apartments" onSubmit={(e) => e.preventDefault()}>
      <div className="filter-seg">
        <label htmlFor="filter-city">Where</label>
        <input id="filter-city" placeholder="Any city" list="filter-cities" value={city}
          onChange={(e) => onCityChange(e.target.value)} />
        <datalist id="filter-cities">
          {(options?.cities || []).map((c) => <option key={c} value={c} />)}
        </datalist>
      </div>
      <div className="filter-seg">
        <label htmlFor="filter-room">Room type</label>
        <select id="filter-room" value={filters.roomType} onChange={(e) => onFilterChange("roomType", e.target.value)}>
          <option value="">Any room type</option>
          {(options?.roomTypes || []).map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
      </div>
      <div className="filter-seg">
        <label htmlFor="filter-type">Property type</label>
        <select id="filter-type" value={filters.propertyType} onChange={(e) => onFilterChange("propertyType", e.target.value)}>
          <option value="">Any property type</option>
          {(options?.propertyTypes || []).map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
      </div>
      <div className="filter-end">
        {active && (
          <button type="button" className="btn ghost small" onClick={onClear}>
            <X className="icon" aria-hidden /> Clear
          </button>
        )}
        <button type="submit" className="btn primary" aria-label="Search">
          <Search className="icon" aria-hidden />
        </button>
      </div>
    </form>
  );
}

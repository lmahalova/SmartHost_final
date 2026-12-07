// Preserve the actual dataset values: this is formatting, not FX conversion.
export function formatEstimatedPrice(value, result) {
  if (value == null) return "—";
  if (result.currency === "UNVERIFIED") {
    const number = Math.round(value).toLocaleString("en-US");
    return result.inferredCurrency ? `${number} ${result.inferredCurrency} (est.)` : `${number} units`;
  }
  return new Intl.NumberFormat("en-US", { style: "currency", currency: result.currency, maximumFractionDigits: 0 }).format(value);
}

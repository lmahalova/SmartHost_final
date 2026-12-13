/** Friendly empty or error state: one illustration, a title, one sentence and one clear action. */
export default function EmptyState({ icon: Icon, title, text, action, role }) {
  return (
    <div className="empty-state card" role={role}>
      <span className="empty-art" aria-hidden><Icon className="icon" /></span>
      <h3>{title}</h3>
      {text && <p>{text}</p>}
      {action}
    </div>
  );
}

import { Checkin } from "../types";

export function CheckinBadge({ checkin }: { checkin: Checkin }) {
  return (
    <span className="checkin-badge" title={`Checked in at ${checkin.location.name}`}>
      <span className="checkin-dot" />
      @ {checkin.location.name}
      {checkin.message && <span className="checkin-msg"> · {checkin.message}</span>}
    </span>
  );
}

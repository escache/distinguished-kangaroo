import { useEffect, useState } from "react";
import { api } from "../api";
import {
  CafeEvent,
  CafeLocation,
  CheckinUser,
  formatEventRange,
  UserProfile,
} from "../types";
import { UserAvatar } from "./UserAvatar";

export function CafePanel({
  user,
  onClose,
  onUpdated,
  onSuggestCafeRoom,
}: {
  user: UserProfile;
  onClose: () => void;
  onUpdated: () => void;
  onSuggestCafeRoom?: () => void;
}) {
  const [tab, setTab] = useState<"checkin" | "events">("checkin");
  const [selectedLocation, setSelectedLocation] = useState<CafeLocation | null>(null);
  const [checkins, setCheckins] = useState<CheckinUser[]>([]);
  const [events, setEvents] = useState<CafeEvent[]>([]);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [showCreateEvent, setShowCreateEvent] = useState(false);
  const [eventTitle, setEventTitle] = useState("");
  const [eventDescription, setEventDescription] = useState("");
  const [eventStarts, setEventStarts] = useState("");
  const [eventEnds, setEventEnds] = useState("");
  const [checkinSuccess, setCheckinSuccess] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const { locations: locs } = await api.getLocations();
      const loc = locs[0] ?? null;
      setSelectedLocation(loc);
      if (loc) {
        const [{ checkins: active }, { events: upcoming }] = await Promise.all([
          api.getLocation(loc.id),
          api.getEvents(loc.id),
        ]);
        setCheckins(active);
        setEvents(upcoming);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load cafe data");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCheckIn = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!selectedLocation) return;
    setSubmitting(true);
    setError(null);
    try {
      const { checkins: active } = await api.checkIn(selectedLocation.id, message);
      setCheckins(active);
      setMessage("");
      setCheckinSuccess(true);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Check-in failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCheckOut = async () => {
    setSubmitting(true);
    try {
      await api.checkOut();
      if (selectedLocation) {
        const { checkins: active } = await api.getLocation(selectedLocation.id);
        setCheckins(active);
      }
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Check-out failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedLocation || !eventStarts) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.createEvent({
        title: eventTitle,
        description: eventDescription,
        locationId: selectedLocation.id,
        startsAt: new Date(eventStarts).toISOString(),
        endsAt: eventEnds ? new Date(eventEnds).toISOString() : undefined,
      });
      setShowCreateEvent(false);
      setEventTitle("");
      setEventDescription("");
      setEventStarts("");
      setEventEnds("");
      const { events: upcoming } = await api.getEvents(selectedLocation.id);
      setEvents(upcoming);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create event");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRsvp = async (eventId: string, status: "going" | "interested" | "none") => {
    try {
      await api.rsvpEvent(eventId, status);
      if (selectedLocation) {
        const { events: upcoming } = await api.getEvents(selectedLocation.id);
        setEvents(upcoming);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "RSVP failed");
    }
  };

  const isCheckedInHere =
    user.checkin?.location.id === selectedLocation?.id;

  return (
    <div className="profile-card-overlay" onClick={onClose}>
      <div
        className="profile-settings cafe-panel"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Corgi Cafe"
      >
        <div className="settings-header">
          <div>
            <h2>Corgi Cafe</h2>
            {selectedLocation && (
              <p className="section-hint">
                {selectedLocation.address} · {selectedLocation.city}
              </p>
            )}
          </div>
          <button type="button" className="profile-card-close" onClick={onClose}>
            ×
          </button>
        </div>

        <div className="cafe-tabs">
          <button
            type="button"
            className={tab === "checkin" ? "active" : ""}
            onClick={() => setTab("checkin")}
          >
            Check in
          </button>
          <button
            type="button"
            className={tab === "events" ? "active" : ""}
            onClick={() => setTab("events")}
          >
            Events
          </button>
        </div>

        {loading && <p className="subtitle">Loading…</p>}
        {error && <p className="form-error">{error}</p>}

        {!loading && tab === "checkin" && selectedLocation && (
          <section className="cafe-section">
            <div className="checkin-status">
              {user.checkin ? (
                <div className="checked-in-banner">
                  <span className="checkin-dot" />
                  You're checked in at <strong>{user.checkin.location.name}</strong>
                  {user.checkin.message && (
                    <span className="checkin-msg"> — {user.checkin.message}</span>
                  )}
                </div>
              ) : (
                <p className="section-hint">Let others know you're building at the cafe.</p>
              )}
            </div>

            {checkinSuccess && (
              <div className="checkin-success-banner">
                <p>You're checked in! Say hi in the Cafe Floor chat.</p>
                {onSuggestCafeRoom && (
                  <button type="button" className="text-btn" onClick={onSuggestCafeRoom}>
                    Go to Cafe Floor →
                  </button>
                )}
              </div>
            )}

            {!isCheckedInHere ? (
              <form className="checkin-form" onSubmit={handleCheckIn} noValidate>
                <label htmlFor="checkin-message">
                  What are you working on? (optional)
                  <input
                    id="checkin-message"
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="e.g. Shipping a new feature"
                    maxLength={140}
                  />
                </label>
                <button type="submit" className="btn-primary" disabled={submitting}>
                  {submitting ? "Checking in…" : `Check in at ${selectedLocation.name}`}
                </button>
              </form>
            ) : (
              <button
                type="button"
                className="secondary-btn"
                onClick={handleCheckOut}
                disabled={submitting}
              >
                Check out
              </button>
            )}

            <h3>Here now ({checkins.length})</h3>
            {checkins.length === 0 ? (
              <p className="section-hint">No one checked in right now.</p>
            ) : (
              <ul className="checkin-list">
                {checkins.map((entry) => (
                  <li key={entry.id} className="checkin-row">
                    <UserAvatar
                      name={entry.user.displayName}
                      avatarUrl={entry.user.avatarUrl}
                      size="small"
                    />
                    <div>
                      <span className="online-name">{entry.user.displayName}</span>
                      {entry.message && (
                        <span className="online-bio">{entry.message}</span>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}

        {!loading && tab === "events" && selectedLocation && (
          <section className="cafe-section">
            <button
              type="button"
              className="create-group-btn"
              onClick={() => setShowCreateEvent(!showCreateEvent)}
            >
              {showCreateEvent ? "Cancel" : "+ Add event or meetup"}
            </button>

            {showCreateEvent && (
              <form onSubmit={handleCreateEvent} className="create-group-form" noValidate>
                <label htmlFor="event-title">
                  Title
                  <input
                    id="event-title"
                    value={eventTitle}
                    onChange={(e) => setEventTitle(e.target.value)}
                    required
                    maxLength={100}
                    placeholder="e.g. Founder coffee meetup"
                  />
                </label>
                <label htmlFor="event-description">
                  Description
                  <textarea
                    id="event-description"
                    value={eventDescription}
                    onChange={(e) => setEventDescription(e.target.value)}
                    maxLength={500}
                    rows={2}
                    placeholder="What's this about?"
                  />
                </label>
                <label htmlFor="event-starts">
                  Starts
                  <input
                    id="event-starts"
                    type="datetime-local"
                    value={eventStarts}
                    onChange={(e) => setEventStarts(e.target.value)}
                    required
                  />
                </label>
                <label htmlFor="event-ends">
                  Ends (optional)
                  <input
                    id="event-ends"
                    type="datetime-local"
                    value={eventEnds}
                    onChange={(e) => setEventEnds(e.target.value)}
                  />
                </label>
                <div className="form-actions">
                  <button type="submit" className="btn-primary" disabled={submitting}>
                    {submitting ? "Creating…" : "Create event"}
                  </button>
                </div>
              </form>
            )}

            <h3>Upcoming at {selectedLocation.name}</h3>
            {events.length === 0 ? (
              <p className="section-hint">No upcoming events. Be the first to add one!</p>
            ) : (
              <ul className="events-list">
                {events.map((event) => (
                  <li key={event.id} className="event-card">
                    <div className="event-time">
                      {formatEventRange(event.startsAt, event.endsAt, selectedLocation.timezone)}
                    </div>
                    <strong>{event.title}</strong>
                    {event.description && (
                      <p className="event-desc">{event.description}</p>
                    )}
                    <p className="event-meta">
                      by {event.creatorName} · {event.rsvpCount} going
                    </p>
                    <div className="event-actions">
                      {event.myRsvp === "going" ? (
                        <button
                          type="button"
                          className="tag-toggle on"
                          onClick={() => handleRsvp(event.id, "none")}
                        >
                          Going ✓
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="tag-toggle off"
                          onClick={() => handleRsvp(event.id, "going")}
                        >
                          RSVP
                        </button>
                      )}
                      {event.creatorId === user.id && (
                        <button
                          type="button"
                          className="icon-btn"
                          onClick={async () => {
                            if (confirm("Delete this event?")) {
                              await api.deleteEvent(event.id);
                              const { events: upcoming } = await api.getEvents(
                                selectedLocation.id
                              );
                              setEvents(upcoming);
                            }
                          }}
                        >
                          ×
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}
      </div>
    </div>
  );
}

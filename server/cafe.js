import db, { expireStaleCheckins, getUserById } from "./db.js";

function serializeLocation(row) {
  return {
    id: row.id,
    name: row.name,
    address: row.address,
    city: row.city,
    slug: row.slug,
    timezone: row.timezone,
  };
}

function serializeEvent(row, extras = {}) {
  return {
    id: row.id,
    title: row.title,
    description: row.description || "",
    locationId: row.location_id,
    locationName: row.location_name ?? extras.locationName,
    creatorId: row.creator_id,
    creatorName: row.creator_name ?? extras.creatorName,
    startsAt: row.starts_at,
    endsAt: row.ends_at ?? null,
    createdAt: row.created_at,
    rsvpCount: row.rsvp_count ?? extras.rsvpCount ?? 0,
    myRsvp: extras.myRsvp ?? null,
  };
}

export function listLocations() {
  return db
    .prepare("SELECT * FROM locations WHERE is_active = 1 ORDER BY name ASC")
    .all()
    .map(serializeLocation);
}

export function getLocation(id) {
  const row = db.prepare("SELECT * FROM locations WHERE id = ? AND is_active = 1").get(id);
  return row ? serializeLocation(row) : null;
}

export function getActiveCheckins(locationId) {
  expireStaleCheckins();
  return db
    .prepare(
      `SELECT c.id, c.message, c.checked_in_at, u.id as user_id, u.display_name, u.avatar_url, u.bio, u.provider
       FROM checkins c
       JOIN users u ON u.id = c.user_id
       WHERE c.location_id = ? AND c.checked_out_at IS NULL
       ORDER BY c.checked_in_at DESC`
    )
    .all(locationId)
    .map((row) => ({
      id: row.id,
      message: row.message || "",
      checkedInAt: row.checked_in_at,
      user: {
        id: row.user_id,
        displayName: row.display_name,
        avatarUrl: row.avatar_url,
        bio: row.bio || "",
        provider: row.provider,
      },
    }));
}

export function checkIn(userId, locationId, message = "") {
  const location = getLocation(locationId);
  if (!location) throw new Error("Location not found");

  const now = Date.now();
  db.prepare(
    "UPDATE checkins SET checked_out_at = ? WHERE user_id = ? AND checked_out_at IS NULL"
  ).run(now, userId);

  const id = crypto.randomUUID();
  db.prepare(
    `INSERT INTO checkins (id, user_id, location_id, message, checked_in_at)
     VALUES (?, ?, ?, ?, ?)`
  ).run(id, userId, locationId, message.trim().slice(0, 140), now);

  return { id, location, checkedInAt: now, message: message.trim().slice(0, 140) };
}

export function checkOut(userId) {
  const result = db
    .prepare(
      "UPDATE checkins SET checked_out_at = ? WHERE user_id = ? AND checked_out_at IS NULL"
    )
    .run(Date.now(), userId);
  if (result.changes === 0) throw new Error("You are not checked in");
}

export function listEvents({ locationId, upcoming = true, limit = 50 } = {}) {
  const now = Date.now();
  let query = `
    SELECT e.*, l.name as location_name, u.display_name as creator_name,
           (SELECT COUNT(*) FROM event_rsvps r WHERE r.event_id = e.id AND r.status = 'going') as rsvp_count
    FROM events e
    JOIN locations l ON l.id = e.location_id
    JOIN users u ON u.id = e.creator_id
    WHERE 1=1
  `;
  const params = [];

  if (locationId) {
    query += " AND e.location_id = ?";
    params.push(locationId);
  }
  if (upcoming) {
    query += " AND (e.ends_at IS NULL OR e.ends_at >= ?) AND e.starts_at >= ?";
    params.push(now - 1000 * 60 * 60 * 24, now - 1000 * 60 * 60 * 2);
  }
  query += " ORDER BY e.starts_at ASC LIMIT ?";
  params.push(limit);

  return db.prepare(query).all(...params).map((row) => serializeEvent(row));
}

export function getEvent(eventId, viewerId) {
  const row = db
    .prepare(
      `SELECT e.*, l.name as location_name, u.display_name as creator_name,
              (SELECT COUNT(*) FROM event_rsvps r WHERE r.event_id = e.id AND r.status = 'going') as rsvp_count
       FROM events e
       JOIN locations l ON l.id = e.location_id
       JOIN users u ON u.id = e.creator_id
       WHERE e.id = ?`
    )
    .get(eventId);

  if (!row) throw new Error("Event not found");

  let myRsvp = null;
  if (viewerId) {
    const rsvp = db
      .prepare("SELECT status FROM event_rsvps WHERE event_id = ? AND user_id = ?")
      .get(eventId, viewerId);
    myRsvp = rsvp?.status ?? null;
  }

  const attendees = db
    .prepare(
      `SELECT u.id, u.display_name, u.avatar_url, r.status
       FROM event_rsvps r
       JOIN users u ON u.id = r.user_id
       WHERE r.event_id = ? AND r.status = 'going'
       ORDER BY r.created_at ASC`
    )
    .all(eventId)
    .map((a) => ({
      id: a.id,
      displayName: a.display_name,
      avatarUrl: a.avatar_url,
      status: a.status,
    }));

  return { ...serializeEvent(row, { myRsvp }), attendees };
}

export function createEvent(userId, { title, description, locationId, startsAt, endsAt }) {
  if (!title?.trim() || title.trim().length < 2) {
    throw new Error("Title must be at least 2 characters");
  }
  if (!locationId) throw new Error("Location is required");
  if (!startsAt) throw new Error("Start time is required");

  const start = new Date(startsAt).getTime();
  if (Number.isNaN(start)) throw new Error("Invalid start time");

  let end = null;
  if (endsAt) {
    end = new Date(endsAt).getTime();
    if (Number.isNaN(end)) throw new Error("Invalid end time");
    if (end <= start) throw new Error("End time must be after start time");
  }

  const location = getLocation(locationId);
  if (!location) throw new Error("Location not found");

  const id = crypto.randomUUID();
  const now = Date.now();
  db.prepare(
    `INSERT INTO events (id, title, description, location_id, creator_id, starts_at, ends_at, created_at, updated_at)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`
  ).run(
    id,
    title.trim().slice(0, 100),
    (description ?? "").trim().slice(0, 500),
    locationId,
    userId,
    start,
    end,
    now,
    now
  );

  db.prepare(
    `INSERT INTO event_rsvps (event_id, user_id, status, created_at) VALUES (?, ?, 'going', ?)`
  ).run(id, userId, now);

  return getEvent(id, userId);
}

export function updateEvent(eventId, userId, { title, description, startsAt, endsAt }) {
  const event = db.prepare("SELECT * FROM events WHERE id = ?").get(eventId);
  if (!event) throw new Error("Event not found");
  if (event.creator_id !== userId) throw new Error("Only the creator can edit this event");

  const now = Date.now();
  let start = event.starts_at;
  let end = event.ends_at;

  if (startsAt) {
    start = new Date(startsAt).getTime();
    if (Number.isNaN(start)) throw new Error("Invalid start time");
  }
  if (endsAt !== undefined) {
    end = endsAt ? new Date(endsAt).getTime() : null;
    if (endsAt && Number.isNaN(end)) throw new Error("Invalid end time");
  }
  if (end && end <= start) throw new Error("End time must be after start time");

  db.prepare(
    `UPDATE events SET title = ?, description = ?, starts_at = ?, ends_at = ?, updated_at = ? WHERE id = ?`
  ).run(
    title?.trim().slice(0, 100) ?? event.title,
    description?.trim().slice(0, 500) ?? event.description,
    start,
    end,
    now,
    eventId
  );

  return getEvent(eventId, userId);
}

export function deleteEvent(eventId, userId) {
  const event = db.prepare("SELECT creator_id FROM events WHERE id = ?").get(eventId);
  if (!event) throw new Error("Event not found");
  if (event.creator_id !== userId) throw new Error("Only the creator can delete this event");
  db.prepare("DELETE FROM events WHERE id = ?").run(eventId);
}

export function setEventRsvp(eventId, userId, status) {
  const event = db.prepare("SELECT id FROM events WHERE id = ?").get(eventId);
  if (!event) throw new Error("Event not found");
  if (!["going", "interested", "none"].includes(status)) {
    throw new Error("Invalid RSVP status");
  }

  if (status === "none") {
    db.prepare("DELETE FROM event_rsvps WHERE event_id = ? AND user_id = ?").run(eventId, userId);
  } else {
    db.prepare(
      `INSERT INTO event_rsvps (event_id, user_id, status, created_at)
       VALUES (?, ?, ?, ?)
       ON CONFLICT(event_id, user_id) DO UPDATE SET status = excluded.status`
    ).run(eventId, userId, status, Date.now());
  }

  return getEvent(eventId, userId);
}

export function registerCafeRoutes(app, { requireUser, broadcastProfileUpdate }) {
  app.get("/api/locations", (_req, res) => {
    res.json({ locations: listLocations() });
  });

  app.get("/api/locations/:id", (req, res) => {
    const location = getLocation(req.params.id);
    if (!location) return res.status(404).json({ error: "Location not found" });
    res.json({ location, checkins: getActiveCheckins(location.id) });
  });

  app.get("/api/locations/:id/checkins", (req, res) => {
    const location = getLocation(req.params.id);
    if (!location) return res.status(404).json({ error: "Location not found" });
    res.json({ location, checkins: getActiveCheckins(location.id) });
  });

  app.post("/api/locations/:id/checkin", requireUser, (req, res) => {
    try {
      const { message } = req.body ?? {};
      const result = checkIn(req.session.userId, req.params.id, message);
      broadcastProfileUpdate(req.session.userId);
      res.json({
        checkin: result,
        checkins: getActiveCheckins(req.params.id),
      });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.post("/api/checkouts", requireUser, (req, res) => {
    try {
      checkOut(req.session.userId);
      broadcastProfileUpdate(req.session.userId);
      res.json({ ok: true });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.get("/api/events", requireUser, (req, res) => {
    const locationId = req.query.locationId || undefined;
    const upcoming = req.query.upcoming !== "false";
    const events = listEvents({ locationId, upcoming }).map((event) => {
      const rsvp = db
        .prepare("SELECT status FROM event_rsvps WHERE event_id = ? AND user_id = ?")
        .get(event.id, req.session.userId);
      return { ...event, myRsvp: rsvp?.status ?? null };
    });
    res.json({ events });
  });

  app.get("/api/events/:id", requireUser, (req, res) => {
    try {
      const event = getEvent(req.params.id, req.session.userId);
      res.json({ event });
    } catch (err) {
      res.status(404).json({ error: err.message });
    }
  });

  app.post("/api/events", requireUser, (req, res) => {
    try {
      const event = createEvent(req.session.userId, req.body ?? {});
      res.json({ event });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.put("/api/events/:id", requireUser, (req, res) => {
    try {
      const event = updateEvent(req.params.id, req.session.userId, req.body ?? {});
      res.json({ event });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.delete("/api/events/:id", requireUser, (req, res) => {
    try {
      deleteEvent(req.params.id, req.session.userId);
      res.json({ ok: true });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.post("/api/events/:id/rsvp", requireUser, (req, res) => {
    try {
      const { status } = req.body ?? {};
      const event = setEventRsvp(req.params.id, req.session.userId, status ?? "going");
      res.json({ event });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });
}

import db, { getUserById, publicProfile, getUserGroupTags } from "./db.js";

const TAG_REGEX = /^[a-z0-9][a-z0-9-]{1,30}[a-z0-9]$/;

function normalizeTag(tag) {
  return tag
    .trim()
    .toLowerCase()
    .replace(/\s+/g, "-")
    .replace(/[^a-z0-9-]/g, "")
    .slice(0, 32);
}

function generateInviteCode() {
  return crypto.randomBytes(4).toString("hex");
}

function serializeGroup(row) {
  if (!row) return null;
  return {
    id: row.id,
    name: row.name,
    tag: row.tag,
    description: row.description || "",
    isPublic: Boolean(row.is_public),
    tagsEnabled: Boolean(row.tags_enabled),
    creatorId: row.creator_id,
    inviteCode: row.invite_code ?? null,
    memberCount: row.member_count ?? getGroupMemberCount(row.id),
    createdAt: row.created_at,
  };
}

function serializeMembership(row) {
  return {
    groupId: row.group_id,
    userId: row.user_id,
    role: row.role,
    tagAllowed: Boolean(row.tag_allowed),
    joinedAt: row.joined_at,
  };
}

function getGroupMemberCount(groupId) {
  return db.prepare("SELECT COUNT(*) as c FROM group_members WHERE group_id = ?").get(groupId).c;
}

export function getGroupById(id) {
  const row = db.prepare("SELECT * FROM groups WHERE id = ?").get(id);
  return row ? serializeGroup(row) : null;
}

export function getGroupByTag(tag) {
  const row = db.prepare("SELECT * FROM groups WHERE tag = ?").get(normalizeTag(tag));
  return row ? serializeGroup(row) : null;
}

export function getMembership(groupId, userId) {
  const row = db
    .prepare("SELECT * FROM group_members WHERE group_id = ? AND user_id = ?")
    .get(groupId, userId);
  return row ? serializeMembership(row) : null;
}

export function isGroupAdmin(groupId, userId) {
  const m = getMembership(groupId, userId);
  return m?.role === "admin";
}

export function getUserGroups(userId) {
  return db
    .prepare(
      `SELECT g.*, gm.role, gm.tag_allowed
       FROM groups g
       JOIN group_members gm ON gm.group_id = g.id
       WHERE gm.user_id = ?
       ORDER BY g.name ASC`
    )
    .all(userId)
    .map((row) => ({
      ...serializeGroup(row),
      role: row.role,
      tagAllowed: Boolean(row.tag_allowed),
    }));
}

export function listPublicGroups() {
  return db
    .prepare(
      `SELECT g.*, (SELECT COUNT(*) FROM group_members gm WHERE gm.group_id = g.id) as member_count
       FROM groups g WHERE g.is_public = 1 ORDER BY g.name ASC`
    )
    .all()
    .map(serializeGroup);
}

export function createGroup({ creatorId, name, tag, description, isPublic }) {
  const normalizedTag = normalizeTag(tag);
  if (!TAG_REGEX.test(normalizedTag)) {
    throw new Error("Tag must be 3–32 characters: lowercase letters, numbers, hyphens");
  }
  if (!name?.trim() || name.trim().length < 2) {
    throw new Error("Group name must be at least 2 characters");
  }

  const existing = db.prepare("SELECT id FROM groups WHERE tag = ?").get(normalizedTag);
  if (existing) throw new Error("This group tag is already taken");

  const id = crypto.randomUUID();
  const now = Date.now();
  const inviteCode = isPublic ? null : generateInviteCode();
  db.prepare(
    `INSERT INTO groups (id, name, tag, description, is_public, creator_id, tags_enabled, invite_code, created_at, updated_at)
     VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?)`
  ).run(
    id,
    name.trim().slice(0, 64),
    normalizedTag,
    (description ?? "").trim().slice(0, 280),
    isPublic ? 1 : 0,
    creatorId,
    inviteCode,
    now,
    now
  );

  db.prepare(
    `INSERT INTO group_members (group_id, user_id, role, tag_allowed, joined_at)
     VALUES (?, ?, 'admin', 1, ?)`
  ).run(id, creatorId, now);

  return getGroupById(id);
}

export function updateGroup(groupId, adminId, { name, description, isPublic, tagsEnabled }) {
  if (!isGroupAdmin(groupId, adminId)) throw new Error("Only admins can update group settings");

  const group = db.prepare("SELECT * FROM groups WHERE id = ?").get(groupId);
  if (!group) throw new Error("Group not found");

  const now = Date.now();
  db.prepare(
    `UPDATE groups SET name = ?, description = ?, is_public = ?, tags_enabled = ?, updated_at = ?
     WHERE id = ?`
  ).run(
    name?.trim().slice(0, 64) ?? group.name,
    description?.trim().slice(0, 280) ?? group.description,
    isPublic !== undefined ? (isPublic ? 1 : 0) : group.is_public,
    tagsEnabled !== undefined ? (tagsEnabled ? 1 : 0) : group.tags_enabled,
    now,
    groupId
  );

  return getGroupById(groupId);
}

export function deleteGroup(groupId, adminId) {
  if (!isGroupAdmin(groupId, adminId)) throw new Error("Only admins can delete the group");
  db.prepare("DELETE FROM groups WHERE id = ?").run(groupId);
}

export function joinGroupByInvite(userId, inviteCode) {
  const code = inviteCode?.trim().toLowerCase();
  if (!code) throw new Error("Invite code is required");

  const group = db.prepare("SELECT * FROM groups WHERE invite_code = ?").get(code);
  if (!group) throw new Error("Invalid invite code");

  const existing = getMembership(group.id, userId);
  if (existing) return getGroupDetails(group.id, userId);

  db.prepare(
    `INSERT INTO group_members (group_id, user_id, role, tag_allowed, joined_at)
     VALUES (?, ?, 'member', 0, ?)`
  ).run(group.id, userId, Date.now());

  return getGroupDetails(group.id, userId);
}

export function regenerateInviteCode(groupId, adminId) {
  if (!isGroupAdmin(groupId, adminId)) throw new Error("Only admins can regenerate invite codes");
  const group = db.prepare("SELECT is_public FROM groups WHERE id = ?").get(groupId);
  if (!group) throw new Error("Group not found");
  if (group.is_public) throw new Error("Public groups do not use invite codes");

  const code = generateInviteCode();
  db.prepare("UPDATE groups SET invite_code = ?, updated_at = ? WHERE id = ?").run(
    code,
    Date.now(),
    groupId
  );
  return code;
}

export function joinGroup(groupId, userId) {
  const group = db.prepare("SELECT * FROM groups WHERE id = ?").get(groupId);
  if (!group) throw new Error("Group not found");
  if (!group.is_public) throw new Error("This is a private group. Ask an admin to add you.");

  const existing = getMembership(groupId, userId);
  if (existing) return existing;

  db.prepare(
    `INSERT INTO group_members (group_id, user_id, role, tag_allowed, joined_at)
     VALUES (?, ?, 'member', 0, ?)`
  ).run(groupId, userId, Date.now());

  return getMembership(groupId, userId);
}

export function leaveGroup(groupId, userId) {
  const group = db.prepare("SELECT creator_id FROM groups WHERE id = ?").get(groupId);
  if (!group) throw new Error("Group not found");
  if (group.creator_id === userId) throw new Error("Creator cannot leave. Transfer admin or delete the group.");

  db.prepare("DELETE FROM group_members WHERE group_id = ? AND user_id = ?").run(groupId, userId);
}

export function addMember(groupId, adminId, targetUserId) {
  if (!isGroupAdmin(groupId, adminId)) throw new Error("Only admins can add members");

  const user = getUserById(targetUserId);
  if (!user) throw new Error("User not found");

  const existing = getMembership(groupId, targetUserId);
  if (existing) return existing;

  db.prepare(
    `INSERT INTO group_members (group_id, user_id, role, tag_allowed, joined_at)
     VALUES (?, ?, 'member', 0, ?)`
  ).run(groupId, targetUserId, Date.now());

  return getMembership(groupId, targetUserId);
}

export function removeMember(groupId, adminId, targetUserId) {
  if (!isGroupAdmin(groupId, adminId)) throw new Error("Only admins can remove members");

  const group = db.prepare("SELECT creator_id FROM groups WHERE id = ?").get(groupId);
  if (group?.creator_id === targetUserId) throw new Error("Cannot remove the group creator");

  db.prepare("DELETE FROM group_members WHERE group_id = ? AND user_id = ?").run(groupId, targetUserId);
}

export function setMemberTagAllowed(groupId, adminId, targetUserId, allowed) {
  if (!isGroupAdmin(groupId, adminId)) throw new Error("Only admins can manage group tags");

  const membership = getMembership(groupId, targetUserId);
  if (!membership) throw new Error("User is not a member of this group");

  db.prepare(
    "UPDATE group_members SET tag_allowed = ? WHERE group_id = ? AND user_id = ?"
  ).run(allowed ? 1 : 0, groupId, targetUserId);

  return getMembership(groupId, targetUserId);
}

export function getGroupMembers(groupId, viewerId) {
  const group = getGroupById(groupId);
  if (!group) throw new Error("Group not found");

  const viewerMembership = viewerId ? getMembership(groupId, viewerId) : null;
  const canViewAll = group.isPublic || viewerMembership;

  if (!canViewAll) {
    return {
      group,
      isPrivate: true,
      canViewMembers: false,
      memberCount: group.memberCount,
      members: null,
    };
  }

  const rows = db
    .prepare(
      `SELECT gm.*, u.display_name, u.avatar_url, u.bio, u.provider
       FROM group_members gm
       JOIN users u ON u.id = gm.user_id
       WHERE gm.group_id = ?
       ORDER BY gm.role DESC, u.display_name ASC`
    )
    .all(groupId);

  return {
    group,
    isPrivate: !group.isPublic,
    canViewMembers: true,
    memberCount: rows.length,
    members: rows.map((row) => ({
      userId: row.user_id,
      displayName: row.display_name,
      avatarUrl: row.avatar_url,
      bio: row.bio || "",
      provider: row.provider,
      role: row.role,
      tagAllowed: Boolean(row.tag_allowed),
      joinedAt: row.joined_at,
      groupTags: getUserGroupTags(row.user_id),
    })),
  };
}

export function getGroupMembersByTag(tag, viewerId) {
  const group = getGroupByTag(tag);
  if (!group) throw new Error("Group not found");

  const result = getGroupMembers(group.id, viewerId);

  if (!result.canViewMembers) {
    return result;
  }

  // When viewing via tag click, show members who are allowed to wear the tag
  const taggedMembers = result.members.filter((m) => m.tagAllowed && group.tagsEnabled);

  return {
    ...result,
    taggedMembers,
    members: result.members,
  };
}

export function getGroupDetails(groupId, viewerId) {
  const group = getGroupById(groupId);
  if (!group) throw new Error("Group not found");

  const viewerMembership = viewerId ? getMembership(groupId, viewerId) : null;
  if (!group.isPublic && !viewerMembership) {
    throw new Error("This is a private group");
  }

  const members = db
    .prepare(
      `SELECT gm.user_id, gm.role, gm.tag_allowed, gm.joined_at, u.display_name, u.avatar_url
       FROM group_members gm
       JOIN users u ON u.id = gm.user_id
       WHERE gm.group_id = ?
       ORDER BY gm.role DESC, u.display_name ASC`
    )
    .all(groupId);

  return {
    ...group,
    myRole: viewerMembership?.role ?? null,
    myTagAllowed: viewerMembership?.tagAllowed ?? false,
    members: members.map((m) => ({
      userId: m.user_id,
      displayName: m.display_name,
      avatarUrl: m.avatar_url,
      role: m.role,
      tagAllowed: Boolean(m.tag_allowed),
      joinedAt: m.joined_at,
    })),
  };
}

export function registerGroupRoutes(app, { requireUser, broadcastProfileUpdate }) {
  app.get("/api/groups", requireUser, (req, res) => {
    const mine = getUserGroups(req.session.userId);
    const discover = listPublicGroups().filter(
      (g) => !mine.some((m) => m.id === g.id)
    );
    res.json({ mine, discover });
  });

  app.post("/api/groups", requireUser, (req, res) => {
    const user = getUserById(req.session.userId);
    if (user?.provider === "anonymous") {
      return res.status(403).json({ error: "Registered accounts required to create groups" });
    }

    try {
      const { name, tag, description, isPublic } = req.body ?? {};
      const group = createGroup({
        creatorId: req.session.userId,
        name,
        tag,
        description,
        isPublic: isPublic !== false,
      });
      broadcastProfileUpdate(req.session.userId);
      res.json({ group: getGroupDetails(group.id, req.session.userId) });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.get("/api/groups/by-tag/:tag", requireUser, (req, res) => {
    try {
      const result = getGroupMembersByTag(req.params.tag, req.session.userId);
      res.json(result);
    } catch (err) {
      res.status(404).json({ error: err.message });
    }
  });

  app.get("/api/groups/:id", requireUser, (req, res) => {
    try {
      const group = getGroupDetails(req.params.id, req.session.userId);
      res.json({ group });
    } catch (err) {
      res.status(err.message.includes("private") ? 403 : 404).json({ error: err.message });
    }
  });

  app.put("/api/groups/:id", requireUser, (req, res) => {
    try {
      const group = updateGroup(req.params.id, req.session.userId, req.body ?? {});
      broadcastProfileUpdate(req.session.userId);
      res.json({ group: getGroupDetails(group.id, req.session.userId) });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.delete("/api/groups/:id", requireUser, (req, res) => {
    try {
      deleteGroup(req.params.id, req.session.userId);
      res.json({ ok: true });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.post("/api/groups/join-by-invite", requireUser, (req, res) => {
    try {
      const { inviteCode } = req.body ?? {};
      const group = joinGroupByInvite(req.session.userId, inviteCode);
      broadcastProfileUpdate(req.session.userId);
      res.json({ group });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.post("/api/groups/:id/regenerate-invite", requireUser, (req, res) => {
    try {
      const inviteCode = regenerateInviteCode(req.params.id, req.session.userId);
      res.json({ inviteCode, group: getGroupDetails(req.params.id, req.session.userId) });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.post("/api/groups/:id/join", requireUser, (req, res) => {
    try {
      joinGroup(req.params.id, req.session.userId);
      res.json({ group: getGroupDetails(req.params.id, req.session.userId) });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.post("/api/groups/:id/leave", requireUser, (req, res) => {
    try {
      leaveGroup(req.params.id, req.session.userId);
      broadcastProfileUpdate(req.session.userId);
      res.json({ ok: true });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.post("/api/groups/:id/members", requireUser, (req, res) => {
    try {
      const { userId } = req.body ?? {};
      if (!userId) return res.status(400).json({ error: "userId is required" });
      addMember(req.params.id, req.session.userId, userId);
      res.json({ group: getGroupDetails(req.params.id, req.session.userId) });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.delete("/api/groups/:id/members/:userId", requireUser, (req, res) => {
    try {
      removeMember(req.params.id, req.session.userId, req.params.userId);
      broadcastProfileUpdate(req.params.userId);
      res.json({ group: getGroupDetails(req.params.id, req.session.userId) });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });

  app.put("/api/groups/:id/members/:userId/tag", requireUser, (req, res) => {
    try {
      const { allowed } = req.body ?? {};
      setMemberTagAllowed(req.params.id, req.session.userId, req.params.userId, Boolean(allowed));
      broadcastProfileUpdate(req.params.userId);
      res.json({ group: getGroupDetails(req.params.id, req.session.userId) });
    } catch (err) {
      res.status(400).json({ error: err.message });
    }
  });
}

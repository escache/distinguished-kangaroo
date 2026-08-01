import { GroupTag } from "../types";

export function GroupTagPill({
  tag,
  onClick,
}: {
  tag: GroupTag;
  onClick?: (tag: GroupTag) => void;
}) {
  const content = (
    <>
      {tag.name}
      {!tag.isPublic && <span className="tag-private" title="Private group">🔒</span>}
    </>
  );

  if (onClick) {
    return (
      <button
        type="button"
        className={`group-tag ${tag.isPublic ? "public" : "private"}`}
        onClick={() => onClick(tag)}
        title={`View members of ${tag.name}`}
      >
        {content}
      </button>
    );
  }

  return (
    <span className={`group-tag ${tag.isPublic ? "public" : "private"}`}>
      {content}
    </span>
  );
}

export function GroupTagList({
  tags,
  onTagClick,
}: {
  tags: GroupTag[];
  onTagClick?: (tag: GroupTag) => void;
}) {
  if (!tags.length) return null;

  return (
    <div className="group-tag-list">
      {tags.map((tag) => (
        <GroupTagPill key={tag.id} tag={tag} onClick={onTagClick} />
      ))}
    </div>
  );
}

// Turns a Trello board into what the design team's page expects. Same rules as server.py, which runs on the Mac.
export const HEALTH = ["On Track", "At Risk", "Delayed", "Paused", "Pending Feedback", "To Follow-up"];
export const BAU = "Recurring / BAU";
// Each column is known by its Trello id, so the team can rename it. The name also works, for a new board.
export const SETTINGS = {
  finished: ["Completed", "6b2b996e7335a5a463a9156c"],
  recurring: ["Recurring Tasks", "6b2b995e8c81fba2eed5da7c"],
  healthFromList: { "Pending/KIV": "Paused", "6b2b9963f8793e73839dccb5": "Paused" } as Record<string, string>,
};
// deno-lint-ignore no-explicit-any
type Any = any;

export function dated(text: string): string | null {
  const m = /^\s*(\d{1,2})\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+(\d{4}))?\s*(?:\||-|\u2013|:)\s*(\S.*)$/i.exec(text);
  if (!m) return null;
  return `${Number(m[1])} ${m[2][0].toUpperCase()}${m[2].slice(1, 3).toLowerCase()}${m[3] ? " " + m[3] : ""} | ${m[4].trim()}`;
}

// A checklist with a date in its name counts as one review. Otherwise each dated line counts.
export function reviews(checklists: Any[]) {
  const pick = (i: Any) => ({ state: i.state });
  return checklists.flatMap((c) => {
    const items = c.checkItems ?? [], name = dated(c.name);
    if (name) return [{ id: c.id, name, checkItems: items.map(pick) }];
    return items.filter((i: Any) => dated(i.name)).map((i: Any) => ({ id: i.id, name: dated(i.name), checkItems: [pick(i)] }));
  });
}

export function initials(name: string) {
  const w = name.split(/\s+/).filter(Boolean);
  return (w.length > 1 ? w[0][0] + w[w.length - 1][0] : name.slice(0, 2)).toUpperCase();
}

export function shape(board: Any, leaveOut: string[]) {
  const lists = new Map<string, Any>(board.lists.map((l: Any) => [l.id, l]));
  const team = board.members.filter((m: Any) => !leaveOut.includes(m.username))
    .sort((a: Any, b: Any) => a.fullName.toLowerCase().localeCompare(b.fullName.toLowerCase()));
  const who = new Set(team.map((m: Any) => m.id));
  const cards: Any[] = [];
  for (const c of board.cards) {
    const l = lists.get(c.idList) ?? { name: "Unknown list", closed: false };
    if (l.closed || c.dueComplete || [l.name, l.id].some((x) => SETTINGS.finished.includes(x))) continue;
    const labels: string[] = c.labels.map((x: Any) => x.name).filter(Boolean);
    if ([l.name, l.id].some((x) => SETTINGS.recurring.includes(x)) && !labels.includes(BAU)) labels.push(BAU);
    const health = SETTINGS.healthFromList[l.id] ?? SETTINGS.healthFromList[l.name];
    if (health && !labels.some((x) => HEALTH.includes(x))) labels.push(health);
    const blocker = /^[ \t*_#-]*blocker[ \t*_]*:[ \t*_]*([^\s*_].*)$/im.exec(c.desc ?? "");
    cards.push({
      id: cards.length, name: c.name, stageName: l.name, owner: c.idMembers.find((m: string) => who.has(m)) ?? null,
      labels: labels.map((name) => ({ name })), start: c.start, due: c.due, dateLastActivity: c.dateLastActivity,
      shortUrl: c.shortUrl, note: blocker ? blocker[1].trim() : "",
      checklists: reviews(board.checklists.filter((k: Any) => k.idCard === c.id)),
    });
  }
  return {
    team: { ids: team.map((m: Any) => m.id), names: team.map((m: Any) => m.fullName), initials: team.map((m: Any) => initials(m.fullName)), board: board.name },
    cards,
  };
}

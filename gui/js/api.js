async function j(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}
export const api = {
  status: () => j("/api/status"), job: () => j("/api/job"), policies: () => j("/api/policies"),
  episodes: () => j("/api/episodes"), episode: f => j("/api/episodes/" + encodeURIComponent(f)),
  validate: text => j("/api/validate", { text }), start: cfg => j("/api/runs", cfg),
};

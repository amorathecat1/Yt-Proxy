// One short-lived, account-free session per request. Never request player scripts.
import {
  Innertube
} from 'youtubei.js';
const key = process.argv[2];
const idOK = /^[A-Za-z0-9_-]{11}$/;
const picks = new Map();

function add(entry) {
  if (entry.type === 'ItemSection') return entry.contents?.forEach(add);
  if (entry.type === 'RichItem') return add(entry.content);
  if (!['LockupView', 'Video', 'CompactVideo', 'GridVideo'].includes(entry.type)) return;
  if (entry.content_type && entry.content_type !== 'VIDEO') return;
  const id = entry.content_id || entry.id;
  const title = (entry.metadata?.title || entry.title)?.toString();
  if (!id || !idOK.test(id) || id === key || !title) return;
  const by = entry.metadata?.metadata?.metadata_rows?.[0]?.metadata_parts?.[0]?.text?.toString() || entry.author?.name || '';
  picks.set(id, {
    id,
    title,
    by,
    duration: entry.duration?.text || ''
  });
}
try {
  const yt = await Innertube.create({
    generate_session_locally: true,
    retrieve_player: false
  });
  let entries;
  if (key === 'home') {
    entries = (await yt.getHomeFeed()).videos;
  } else {
    if (!idOK.test(key)) throw Error('Invalid ID');
    const data = await yt.actions.execute('/next', {
      videoId: key,
      parse: true
    });
    entries = data.contents?.item()?.secondary_results;
    if (!entries) throw Error('Missing secondary results');
  }
  entries.forEach(add);
  console.log(JSON.stringify({
    items: [...picks.values()]
  }));
} catch (e) {
  console.error('Feed unavailable:', e.name, e.message?.slice(0, 100));
  process.exitCode = 1;
}

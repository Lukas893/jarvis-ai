export const APP_CONFIG = {
  name: "Spotify",
  slug: "spotify",
  tagline: "Your music, your way",
  domain: "music_streaming",
  liveConnector: "music_charts",
  requiresMedia: true,
  heroHeadline: "Discover new sounds",
  heroSubtitle: "Explore playlists, podcasts, and more",
  liveEndpoints: {
    charts: "/api/clone_backend/music/charts",
    search: "/api/clone_backend/music/search?q={query}",
    stream: "/api/music_stream?q={query}&preview={previewUrl}",
    lyrics: "/api/lyrics?q={query}"
  }
};

export const ROUTES = [
  {
    id: "criar",
    label: "Criar",
    path: "/criar",
    icon: "✏️",
    description: "Create a new playlist or collection"
  },
  {
    id: "criar_playlist",
    label: "Criar playlist",
    path: "/criar_playlist",
    icon: "🎵",
    description: "Build a custom playlist from your favorites"
  },
  {
    id: "explore_podcasts",
    label: "Explore podcasts",
    path: "/explore_podcasts",
    icon: "🎙️",
    description: "Browse the latest podcast episodes"
  },
  {
    id: "podcasts_web",
    label: "Podcasts Web",
    path: "/intl-pt/genre/podcasts-web",
    icon: "🌐",
    description: "Web‑based podcast discovery"
  }
];

export const CATEGORIES = [
  "Todos",
  "Pop",
  "Rock",
  "Hip‑Hop",
  "Jazz",
  "Podcast"
];

export const CATALOG = [
  {
    id: "item_01",
    title: "Echoes of Tomorrow",
    artist: "Nova Pulse",
    album: "Future Frequencies",
    category: "Pop",
    duration: "3:45",
    plays: 1245678,
    badge: "New",
    year: 2026,
    description: "A synth‑driven track that blends nostalgic melodies with futuristic beats.",
    cover: "./assets/cover_01.svg",
    audioUrl: "./assets/audio/track_01.wav"
  },
  {
    id: "item_02",
    title: "Midnight Riff",
    artist: "The Velvet Strings",
    album: "Nocturnal",
    category: "Rock",
    duration: "4:12",
    plays: 987654,
    badge: "Trending",
    year: 2026,
    description: "Electric guitar solos that capture the essence of a midnight jam session.",
    cover: "./assets/cover_02.svg",
    audioUrl: "./assets/audio/track_02.wav"
  },
  {
    id: "item_03",
    title: "Soulful Breeze",
    artist: "Luna & The Clouds",
    album: "Sky High",
    category: "Jazz",
    duration: "5:03",
    plays: 456789,
    badge: "Classic",
    year: 2026,
    description: "Smooth saxophone melodies paired with gentle piano chords.",
    cover: "./assets/cover_03.svg",
    audioUrl: "./assets/audio/track_03.wav"
  },
  {
    id: "item_04",
    title: "Urban Pulse",
    artist: "Beat Street Crew",
    album: "City Lights",
    category: "Hip‑Hop",
    duration: "3:27",
    plays: 321654,
    badge: "Hot",
    year: 2026,
    description: "Hard‑hitting beats and lyrical flow that energize the streets.",
    cover: "./assets/cover_04.svg",
    audioUrl: "./assets/audio/track_04.wav"
  },
  {
    id: "item_05",
    title: "Echoes of the Past",
    artist: "Historical Voices",
    album: "Time Capsule",
    category: "Podcast",
    duration: "1:02:15",
    plays: 654321,
    badge: "Featured",
    year: 2026,
    description: "A deep dive into historical events with expert interviews.",
    cover: "./assets/cover_05.svg",
    audioUrl: "./assets/audio/track_05.wav"
  },
  {
    id: "item_06",
    title: "Solar Flare",
    artist: "Stellar Beats",
    album: "Cosmic Groove",
    category: "Pop",
    duration: "3:58",
    plays: 789012,
    badge: "New",
    year: 2026,
    description: "Bright, energetic pop with a space‑themed twist.",
    cover: "./assets/cover_06.svg",
    audioUrl: "./assets/audio/track_06.wav"
  },
  {
    id: "item_07",
    title: "Rainy Day Blues",
    artist: "Blue Horizon",
    album: "Melancholy",
    category: "Rock",
    duration: "4:45",
    plays: 543210,
    badge: "Classic",
    year: 2026,
    description: "A soulful rock ballad that captures the mood of a rainy afternoon.",
    cover: "./assets/cover_07.svg",
    audioUrl: "./assets/audio/track_07.wav"
  },
  {
    id: "item_08",
    title: "Jazz in the City",
    artist: "Urban Jazz Collective",
    album: "Nightlife",
    category: "Jazz",
    duration: "5:30",
    plays: 210987,
    badge: "Trending",
    year: 2026,
    description: "An urban jazz experience with live improvisation.",
    cover: "./assets/cover_08.svg",
    audioUrl: "./assets/audio/track_08.wav"
  },
  {
    id: "item_09",
    title: "Podcast: The Future of Music",
    artist: "Music Insider",
    album: "Industry Insights",
    category: "Podcast",
    duration: "0:45:00",
    plays: 98765,
    badge: "Featured",
    year: 2026,
    description: "Experts discuss emerging trends in the music industry.",
    cover: "./assets/cover_09.svg",
    audioUrl: "./assets/audio/track_09.wav"
  },
  {
    id: "item_10",
    title: "Hip‑Hop Revolution",
    artist: "Urban Legends",
    album: "Revolution",
    category: "Hip‑Hop",
    duration: "3:15",
    plays: 876543,
    badge: "Hot",
    year: 2026,
    description: "A powerful hip‑hop anthem that calls for change.",
    cover: "./assets/cover_10.svg",
    audioUrl: "./assets/audio/track_10.wav"
  },
  {
    id: "item_11",
    title: "Ambient Dreams",
    artist: "Ethereal Soundscape",
    album: "Dreamscape",
    category: "Pop",
    duration: "6:02",
    plays: 345678,
    badge: "New",
    year: 2026,
    description: "Ambient pop that soothes the mind and relaxes the soul.",
    cover: "./assets/cover_11.svg",
    audioUrl: "./assets/audio/track_11.wav"
  },
  {
    id: "item_12",
    title: "Podcast: The Art of Storytelling",
    artist: "Narrative Masters",
    album: "Storytelling Series",
    category: "Podcast",
    duration: "1:15:30",
    plays: 123456,
    badge: "Featured",
    year: 2026,
    description: "A deep exploration of narrative techniques in modern media.",
    cover: "./assets/cover_12.svg",
    audioUrl: "./assets/audio/track_12.wav"
  }
];

export const COLLECTIONS = [
  {
    id: "collection_01",
    title: "Top Hits 2026",
    subtitle: "The most streamed tracks of the year",
    itemIds: ["item_01", "item_06", "item_11"],
    cover: "./assets/cover_01.svg"
  },
  {
    id: "collection_02",
    title: "Podcast Highlights",
    subtitle: "Must‑listen episodes across genres",
    itemIds: ["item_05", "item_09", "item_12"],
    cover: "./assets/cover_05.svg"
  },
  {
    id: "collection_03",
    title: "Rock Classics",
    subtitle: "Timeless rock anthems",
    itemIds: ["item_02", "item_07"],
    cover: "./assets/cover_02.svg"
  },
  {
    id: "collection_04",
    title: "Jazz Vibes",
    subtitle: "Smooth and sophisticated jazz",
    itemIds: ["item_03", "item_08"],
    cover: "./assets/cover_03.svg"
  }
];
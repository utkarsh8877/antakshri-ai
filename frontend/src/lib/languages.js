export const LANGUAGES = [
  { code: "hi-IN", label: "Hindi", native: "हिन्दी" },
  { code: "pa-IN", label: "Punjabi", native: "ਪੰਜਾਬੀ" },
  { code: "bn-IN", label: "Bengali", native: "বাংলা" },
  { code: "ta-IN", label: "Tamil", native: "தமிழ்" },
  { code: "te-IN", label: "Telugu", native: "తెలుగు" },
  { code: "mr-IN", label: "Marathi", native: "मराठी" },
  { code: "gu-IN", label: "Gujarati", native: "ગુજરાતી" },
  { code: "kn-IN", label: "Kannada", native: "ಕನ್ನಡ" },
  { code: "ml-IN", label: "Malayalam", native: "മലയാളം" },
  { code: "od-IN", label: "Odia", native: "ଓଡ଼ିଆ" },
  { code: "en-IN", label: "English", native: "English" },
];

export const AVATARS = ["🎤", "🥁", "🎸", "🎧", "🎶", "🪩", "🎹", "🔥", "🌟", "🪘"];

// Instant demo chips so judges can test the exact Punjabi -> Bengali flow in 1 click.
export const DEMO_CLIPS = [
  {
    label: "Punjabi: ends in 'na' (N)",
    lang: "pa-IN",
    text: "mundian to bach ke rakhna",
    badge: "pa → N",
  },
  {
    label: "Bengali: 'nodi...' (N)",
    lang: "bn-IN",
    text: "nodi bhora dheu",
    badge: "bn → N",
  },
  {
    label: "Bengali: 'tumi...' (T)",
    lang: "bn-IN",
    text: "tumi jake bhalobasho",
    badge: "bn → T",
  },
  {
    label: "Hindi: 'na' spam (Fake)",
    lang: "hi-IN",
    text: "na na na na",
    badge: "spam",
  },
];

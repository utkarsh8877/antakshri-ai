import React from "react";

// The server stores a player's avatar as an emoji. The app draws its own picture for each.
const PICTURES = {
  "🎤": <><rect x="8.5" y="2" width="7" height="12" rx="3.5" /><path d="M5 11a7 7 0 0 0 14 0M12 18v4M8 22h8" className="line" /></>,
  "🥁": <><ellipse cx="12" cy="8" rx="9" ry="4" /><path d="M3 11.5c2 2.4 5.200 3.500 9 3.500s7-1.100 9-3.500V17c0 2.200-4 4-9 4s-9-1.800-9-4z" /><path d="M14 7 21 2M10 7 3 2" className="line" /></>,
  "🎸": <><path d="M13.500 8.500c-2-1.500-4.500-.8-5.300 1.200-.5 1.300-1.700 1.500-2.900 2C2.500 13 1.800 16.500 4.600 19.400s6.300 2.200 7.700-.7c.5-1.200.7-2.400 2-2.900 2-.8 2.700-3.300 1.200-5.300z" /><path d="m13 11 7.500-7.500M19 2l3 3" className="line" /></>,
  "🎧": <><path d="M4 15v-3a8 8 0 0 1 16 0v3" className="line" /><rect x="2.500" y="13" width="5" height="8" rx="2" /><rect x="16.500" y="13" width="5" height="8" rx="2" /></>,
  "🎶": <><path d="M9 18V5l11-2.500V15.500" className="line" /><path d="M9 5l11-2.500v4L9 9z" /><ellipse cx="6" cy="18.500" rx="3.500" ry="2.800" /><ellipse cx="17" cy="16" rx="3.500" ry="2.800" /></>,
  "🪩": <><path d="M12 1v5" className="line" /><path d="M12 5a8.500 8.500 0 1 0 0 17 8.500 8.500 0 0 0 0-17zm-1 2v3.500H5.500A7 7 0 0 1 11 7zm2 0a7 7 0 0 1 5.500 3.500H13zm-8 5.500h6V16H5.300a7 7 0 0 1-.3-3.500zm8 0h6a7 7 0 0 1-.3 3.500H13zM6.500 18H11v2.300A7 7 0 0 1 6.500 18zm6.500 0h4.500a7 7 0 0 1-4.500 2.300z" fillRule="evenodd" /></>,
  "🎹": <path d="M3 4h18a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zm1 9v5h3.500v-5zm5.500 0v5h5v-5zm7 0v5H20v-5z" fillRule="evenodd" />,
  "🔥": <path d="M12.500 1.500c.8 4-4.800 6.300-6.300 10.500C4.600 16.800 7.500 22 12.200 22c4.500 0 7.300-3.500 7.300-7.500 0-3-1.500-5-3-6.800-.3 1.500-.8 2.500-2 3.200.6-3.800-.2-7-2-9.400z" />,
  "🌟": <path d="m12 1.500 3.200 6.800 7.300 1-5.300 5.200 1.300 7.400L12 18.300l-6.500 3.600 1.300-7.400L1.500 9.300l7.300-1z" />,
  "🪘": <><path d="M5 5c2 4 2 10 0 14h14c-2-4-2-10 0-14z" transform="rotate(90 12 12)" /><path d="M5 5v14M19 5v14" className="line" /></>,
  "🐦": <path d="M2 9.500 6.200 8C7 5 9.300 3.500 12 3.500c3 0 5 2 5.300 4.800L22 20l-6-2.800c-1.300 1-3 1.500-4.800 1.500C7.500 18.700 5 15.800 5 12v-1zm8-2.300a1.200 1.200 0 1 0 0 2.400 1.200 1.200 0 0 0 0-2.400z" fillRule="evenodd" />,
};

export function PlayerIcon({ avatar }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      {PICTURES[avatar] || PICTURES["🎤"]}
    </svg>
  );
}

export const StopIcon = () => (
  <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
    <rect x="5" y="5" width="14" height="14" rx="2" />
  </svg>
);

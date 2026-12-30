/** Drawn in the page, not loaded as a picture, so that its words follow the theme. */
export default function Logo({ label = "Study Assistant" }: { label?: string }) {
  return (
    <svg role="img" aria-label={label} width="216" height="36" viewBox="0 0 240 40">
      <defs>
        <linearGradient id="logo-colours" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--logo-from)" />
          <stop offset="1" stopColor="var(--logo-to)" />
        </linearGradient>
      </defs>
      <rect width="40" height="40" rx="11" fill="url(#logo-colours)" />
      <path d="M20 10 L34 16.5 L20 23 L6 16.5 Z" fill="#fff" />
      <path
        d="M12 20.2 V26 C12 28.4 15.6 30.5 20 30.5 C24.4 30.5 28 28.4 28 26 V20.2 L20 24 Z"
        fill="#fff"
        opacity=".85"
      />
      <path d="M32.5 17.5 V25" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" />
      <text x="52" y="27" fontSize="21" fontWeight="700" fill="currentColor">
        Study Assistant
      </text>
    </svg>
  );
}

import { useId } from 'react';

interface ShanayaLogoProps {
  size?: number;
  showWordmark?: boolean;
  showTagline?: boolean;
  className?: string;
}

export function ShanayaLogo({
  size = 38,
  showWordmark = true,
  showTagline = false,
  className = '',
}: ShanayaLogoProps) {
  const uid = useId().replace(/:/g, '');
  const bgId = `shanaya-bg-${uid}`;
  const strokeId = `shanaya-stroke-${uid}`;
  const silkId = `shanaya-silk-${uid}`;

  return (
    <span className={`inline-flex items-center gap-3 ${className}`}>
      <svg
        width={size}
        height={size}
        viewBox="0 0 512 512"
        aria-hidden="true"
        className="shrink-0 rounded-[22%] shadow-[0_6px_20px_rgba(199,125,150,0.22)] ring-1 ring-white/15"
      >
        <defs>
          <linearGradient id={bgId} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#2e203b" />
            <stop offset="100%" stopColor="#17131E" />
          </linearGradient>
          <linearGradient id={strokeId} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#F2EDE9" />
            <stop offset="50%" stopColor="#E4A7BA" />
            <stop offset="100%" stopColor="#D5AE78" />
          </linearGradient>
          <linearGradient id={silkId} x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#C77D96" />
            <stop offset="100%" stopColor="#D5AE78" />
          </linearGradient>
        </defs>
        <rect width="512" height="512" rx="116" fill={`url(#${bgId})`} />
        <g transform="translate(256, 256) scale(1.28)">
          <path
            d="M 48 -95 C 12 -128 -58 -118 -64 -68 C -70 -12 58 -8 58 54 C 58 108 -14 126 -62 94 C -84 80 -92 58 -76 42 C -62 28 -36 38 -36 58 C -36 38 -10 28 4 42 C 18 56 4 82 -26 98 C -10 112 22 114 52 96"
            fill="none"
            stroke={`url(#${strokeId})`}
            strokeWidth="12"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M 52 96 C 84 78 104 94 94 114 C 84 134 52 128 38 112"
            fill="none"
            stroke={`url(#${silkId})`}
            strokeWidth="6.5"
            strokeLinecap="round"
          />
          <path
            d="M 86 -72 L 90 -58 L 104 -54 L 90 -50 L 86 -36 L 82 -50 L 68 -54 L 82 -58 Z"
            fill="#D5AE78"
          />
        </g>
      </svg>

      {showWordmark && (
        <span className="flex flex-col leading-none">
          <span className="inline-flex items-baseline font-serif text-3xl font-semibold tracking-wide text-ivory">
            Shanaya
            <span className="ml-0.5 text-sm text-champagne" aria-hidden="true">
              ✦
            </span>
          </span>
          {showTagline && (
            <span className="mt-1 text-[10px] tracking-[0.2em] text-blush/75">
              YOUR PRIVATE WORLD
            </span>
          )}
        </span>
      )}
    </span>
  );
}

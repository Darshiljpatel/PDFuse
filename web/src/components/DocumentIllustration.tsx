export function DocumentIllustration() {
  return (
    <svg
      width="118"
      height="112"
      viewBox="0 0 118 112"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className="doc-illustration"
    >
      {/* Back-most tilted sheet */}
      <g transform="rotate(-11 40 60)">
        <rect
          x="14"
          y="16"
          width="58"
          height="78"
          rx="8"
          fill="#FBEAE4"
          stroke="#F19A91"
          strokeWidth="1.5"
        />
      </g>

      {/* Middle tilted sheet */}
      <g transform="rotate(-5 50 58)">
        <rect
          x="22"
          y="14"
          width="60"
          height="80"
          rx="8"
          fill="#FCEFE9"
          stroke="#EF8E84"
          strokeWidth="1.5"
        />
      </g>

      {/* Front upright sheet with folded corner */}
      <path
        d="M42 12H83.5C85.5 12 87.4 12.8 88.8 14.2L99.8 25.2C101.2 26.6 102 28.5 102 30.5V88C102 92.4 98.4 96 94 96H42C37.6 96 34 92.4 34 88V20C34 15.6 37.6 12 42 12Z"
        fill="#FFFFFF"
        stroke="#EE7B74"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      {/* Folded top-right corner */}
      <path
        d="M84 12.5V23.5C84 26.3 86.2 28.5 89 28.5H101.2"
        fill="#FDE8E2"
        stroke="#EE7B74"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* Red PDF badge */}
      <rect x="43" y="29" width="38" height="20" rx="5" fill="#F34F4F" />
      <text
        x="62"
        y="43"
        textAnchor="middle"
        fill="#FFFFFF"
        fontSize="12"
        fontWeight="700"
        fontFamily="Inter Variable, Inter, Segoe UI, sans-serif"
        letterSpacing="0.03em"
      >
        PDF
      </text>

      {/* Minimal document text lines */}
      <rect x="43" y="59" width="46" height="4.5" rx="2.25" fill="#E3DBD7" />
      <rect x="43" y="69.5" width="46" height="4.5" rx="2.25" fill="#E3DBD7" />
      <rect x="43" y="80" width="30" height="4.5" rx="2.25" fill="#E3DBD7" />
    </svg>
  );
}

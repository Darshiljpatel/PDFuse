interface PDFuseLogoProps {
  onClick?: () => void;
}

export function PDFuseLogo({ onClick }: PDFuseLogoProps) {
  return (
    <button
      type="button"
      className="brand-btn"
      onClick={onClick}
      aria-label="PDFuse home"
    >
      <svg
        width="36"
        height="34"
        viewBox="0 0 36 34"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="brand-svg"
      >
        {/* Back tilted coral sheet */}
        <path
          d="M6.2 7.4C6.4 6.1 7.6 5.2 8.9 5.5L21.7 8.4C23 8.7 23.8 10 23.5 11.3L19.9 27.2C19.6 28.5 18.3 29.3 17 29L4.2 26.1C2.9 25.8 2.1 24.5 2.4 23.2L6.2 7.4Z"
          fill="#F67B7B"
        />
        {/* Subtle white separation stroke */}
        <path
          d="M14.5 6.8C14.7 5.5 15.9 4.7 17.2 5L30.2 8C31.5 8.3 32.3 9.6 32 10.9L28.4 26.8C28.1 28.1 26.8 28.9 25.5 28.6L12.5 25.6C11.2 25.3 10.4 24 10.7 22.7L14.5 6.8Z"
          fill="#F34F4F"
          stroke="#FDFBF8"
          strokeWidth="1.6"
        />
      </svg>
      <span className="brand-wordmark">PDFuse</span>
    </button>
  );
}

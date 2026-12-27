export default function JourneyLoader({ onCancel }) {

  return (

    <div className="sr-journey-loader">

      <div className="sr-loader-content">

        <svg
          viewBox="0 0 240 180"
          className="sr-route-animation"
          aria-hidden="true"
        >

          <path
            d="M20 40 H220 M20 90 H220 M20 140 H220
               M50 20 V160 M120 20 V160 M190 20 V160"
            stroke="rgba(255,255,255,0.07)"
            strokeWidth="12"
            strokeLinecap="round"
            fill="none"
          />

          <path
            d="M35 145 H95 Q110 145 110 130
               V85 Q110 70 125 70 H180
               Q195 70 195 55 V30"
            stroke="rgba(52,211,153,0.15)"
            strokeWidth="6"
            strokeLinecap="round"
            fill="none"
          />

          <path
            className="sr-animated-route"
            d="M35 145 H95 Q110 145 110 130
               V85 Q110 70 125 70 H180
               Q195 70 195 55 V30"
            stroke="#34d399"
            strokeWidth="6"
            strokeLinecap="round"
            fill="none"
          />

          <circle
            cx="35"
            cy="145"
            r="8"
            fill="white"
          />

          <circle
            className="sr-loader-destination"
            cx="195"
            cy="30"
            r="9"
            fill="#34d399"
          />

        </svg>

        <div role="status" aria-live="polite">

          <h2>Planning your journey</h2>

          <p>
            Finding walking routes and assessing
            available geographical information.
          </p>

        </div>

        <div className="sr-indeterminate-track">
          <span />
        </div>

        <button
          type="button"
          className="sr-loader-cancel"
          onClick={onCancel}
        >
          Cancel
        </button>

      </div>

    </div>

  );

}

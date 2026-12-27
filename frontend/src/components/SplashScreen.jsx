import { ShieldCheck } from "lucide-react";


export default function SplashScreen({ onContinue }) {

  return (

    <main className="sr-launch">

      <div className="sr-launch-glow" />

      <div className="sr-launch-content">

        <div className="sr-launch-logo">
          <ShieldCheck
            size={82}
            strokeWidth={1.6}
            aria-hidden="true"
          />
        </div>

        <h1>
          SafeRoute <span>AI</span>
        </h1>

        <p>Every step matters.</p>

        <div
          className="sr-launch-progress"
          aria-hidden="true"
        >
          <span />
        </div>

        <button
          type="button"
          className="sr-launch-skip"
          onClick={onContinue}
        >
          Continue
        </button>

      </div>

      <footer>
        SAFETY-AWARE NAVIGATION
      </footer>

    </main>

  );

}

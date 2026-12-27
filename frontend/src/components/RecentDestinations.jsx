import { History } from "lucide-react";

import {
  destinationLabel
} from "../utils/recentDestinations";


export default function RecentDestinations({
  destinations,
  onSelect,
  onClear,
  heading = "Recent destinations",
  disabled = false
}) {

  if (!destinations.length) return null;

  return (

    <section className="sr-recent-destinations">

      <div className="sr-recent-heading">

        <strong>{heading}</strong>

        <button
          type="button"
          className="sr-clear-recent"
          onClick={onClear}
          disabled={disabled}
        >
          Clear
        </button>

      </div>

      <div className="sr-recent-list">

        {destinations.map(destination => (

          <button
            type="button"
            className="sr-recent-chip"
            key={`${destination.latitude}:${destination.longitude}`}
            title={destination.display_name || destination.name}
            aria-label={`Select ${destinationLabel(destination)}`}
            disabled={disabled}
            onClick={() => onSelect(destination)}
          >

            <History size={14} />

            <span>
              {destinationLabel(destination)}
            </span>

          </button>

        ))}

      </div>

    </section>

  );

}

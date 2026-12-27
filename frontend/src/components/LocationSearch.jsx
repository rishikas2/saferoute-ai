import { useEffect, useId, useRef, useState } from "react";
import { Search, MapPin } from "lucide-react";
import { searchDestination } from "../services/api.js";


export default function LocationSearch({
  label,
  selected,
  onSelect,
  disabled = false
}) {

  const inputId = useId();
  const requestRef = useRef(null);

  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    return () => requestRef.current?.abort();
  }, []);

  async function submit(event) {

    event.preventDefault();

    if (disabled || busy) return;

    const text = query.trim();

    if (text.length < 3 || text.length > 150) {
      setError("Enter between 3 and 150 characters.");
      return;
    }

    requestRef.current?.abort();

    const controller = new AbortController();

    requestRef.current = controller;

    setBusy(true);
    setError("");
    setResults([]);

    try {

      const response = await searchDestination(
        text,
        controller.signal
      );

      if (
        requestRef.current !== controller ||
        controller.signal.aborted
      ) return;

      const list = Array.isArray(response)
        ? response
        : response.results;

      if (!Array.isArray(list)) {
        throw new Error("Unexpected search response.");
      }

      const valid = list.filter(place =>
        Number.isFinite(place?.latitude) &&
        Number.isFinite(place?.longitude) &&
        Math.abs(place.latitude) <= 90 &&
        Math.abs(place.longitude) <= 180
      );

      setResults(valid);

      if (!valid.length) {
        setError("No matching locations found.");
      }

    } catch (err) {

      if (
        requestRef.current === controller &&
        !controller.signal.aborted
      ) {
        setError(err.message || "Search unavailable.");
      }

    } finally {

      if (requestRef.current === controller) {
        requestRef.current = null;
        setBusy(false);
      }

    }

  }

  return (

    <section
      className="sr-location-search"
      aria-busy={busy}
    >

      <label htmlFor={inputId}>{label}</label>

      <form
        className="sr-location-search-form"
        onSubmit={submit}
      >

        <input
          id={inputId}
          value={query}
          maxLength={150}
          disabled={disabled}
          placeholder={
            label === "Destination"
              ? "Enter destination"
              : "Enter starting location"
          }
          onChange={(event) => {

            requestRef.current?.abort();
            requestRef.current = null;

            setBusy(false);
            setQuery(event.target.value);
            setResults([]);
            setError("");

          }}
        />

        <button
          type="submit"
          disabled={
            disabled ||
            busy ||
            query.trim().length < 3
          }
          aria-label={`Search ${label.toLowerCase()}`}
        >
          <Search size={18} />
        </button>

      </form>

      {busy && (
        <p className="sr-search-loading" role="status">
          Searching locations...
        </p>
      )}

      {error && (
        <p className="route-helper" role="alert">
          {error}
        </p>
      )}

      {results.length > 0 && (

        <div className="sr-search-results">

          {results.map((place, index) => (

            <button
              type="button"
              key={`${place.id}-${index}`}
              disabled={disabled}
              onClick={() => {

                setResults([]);
                setQuery("");

                onSelect(place);

              }}
            >

              <MapPin size={17} />

              <span>

                <strong>
                  {place.name || place.display_name}
                </strong>

                <small>{place.display_name}</small>

              </span>

            </button>

          ))}

          <small className="muted">
            OpenStreetMap contributors
          </small>

        </div>

      )}

      {selected && (

        <div className="sr-chosen-place">

          <MapPin size={16} />

          <span>
            {selected.name || selected.display_name}
          </span>

        </div>

      )}

    </section>

  );

}

import { useState } from "react";
import { Search, MapPin, LoaderCircle } from "lucide-react";
import { searchDestination } from "../services/api";

export default function SearchPanel({ onSelect }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);

  async function handleSearch(event) {
    event.preventDefault();

    if (loading) return;

    if (query.trim().length < 3) {
      setError("Enter at least three characters.");
      return;
    }

    setLoading(true);
    setError("");
    setResults([]);
    setSelected(null);
    onSelect(null);

    try {
      const data = await searchDestination(query);

      setResults(data.results);

      if (data.results.length === 0) {
        setError("No destinations found. Try a different place name.");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function selectResult(result) {
    setSelected(result);
    setQuery(result.name);
    setResults([]);
    onSelect(result);
  }

  return (
    <div className="destination-search">
      <form onSubmit={handleSearch}>
        <label htmlFor="destination-input">
          Destination
        </label>

        <input
          id="destination-input"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setSelected(null);
            setResults([]);
            setError("");
            onSelect(null);
          }}
          placeholder="Enter destination"
          disabled={loading}
          required
        />

        <button
          type="submit"
          className="primary-button"
          disabled={loading}
        >
          {loading ? (
            <LoaderCircle size={18} className="search-spinner" />
          ) : (
            <Search size={18} />
          )}

          {loading ? "Searching..." : "Search destination"}
        </button>
      </form>

      {error && <p className="error" role="alert">{error}</p>}

      {results.length > 0 && (
        <div className="search-results">
          <small>Select your destination</small>

          {results.map((result) => (
            <button
              type="button"
              className="search-result"
              key={result.id}
              onClick={() => selectResult(result)}
            >
              <MapPin size={20} />

              <div>
                <strong>{result.name}</strong>
                <small>{result.display_name}</small>
              </div>
            </button>
          ))}

          <small>Search data: OpenStreetMap contributors</small>
        </div>
      )}

      {selected && (
        <div className="selected-destination">
          <MapPin size={20} />

          <div>
            <strong>{selected.name}</strong>
            <small>{selected.display_name}</small>
          </div>
        </div>
      )}
    </div>
  );
}

import { useEffect, useRef, useState } from "react";
import { Search, MapPin, LoaderCircle } from "lucide-react";

import { searchDestination } from "../services/api";

import {
  normalizeDestinationQuery,
  validateDestinationQuery,
  validateSearchResults,
  isValidDestination
} from "../utils/destination";


export default function SearchPanel({ selected, onSelect }) {

  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const requestRef = useRef(null);


  useEffect(() => {
    return () => {
      requestRef.current?.abort();
      requestRef.current = null;
    };
  }, []);


  function cancelSearch() {
    requestRef.current?.abort();
    requestRef.current = null;
    setLoading(false);
  }


  function handleQueryChange(event) {

    cancelSearch();

    setQuery(event.target.value);
    setResults([]);
    setError("");

    onSelect(null);
  }


  async function handleSearch(event) {

    event.preventDefault();

    cancelSearch();

    setResults([]);
    setError("");

    onSelect(null);

    const normalizedQuery =
      normalizeDestinationQuery(query);

    const validationError =
      validateDestinationQuery(normalizedQuery);

    if (validationError) {
      setError(validationError);
      return;
    }

    const controller = new AbortController();

    requestRef.current = controller;

    setLoading(true);


    function isActive() {
      return (
        requestRef.current === controller &&
        !controller.signal.aborted
      );
    }


    try {

      const data = await searchDestination(
        normalizedQuery,
        controller.signal
      );

      if (!isActive()) return;

      const validResults = validateSearchResults(data);

      setResults(validResults);

      if (validResults.length === 0) {
        setError(
          "No destinations found. Try a different place name or locality."
        );
      }

    } catch (err) {

      if (!isActive()) return;

      setError(
        err.message ||
        "Destination search failed. Please try again."
      );

    } finally {

      if (requestRef.current === controller) {
        requestRef.current = null;
        setLoading(false);
      }
    }
  }


  function selectResult(result) {

    if (!isValidDestination(result)) {
      setError("Invalid destination coordinates.");
      return;
    }

    cancelSearch();

    setQuery(result.name);
    setResults([]);
    setError("");

    onSelect(result);
  }


  return (
    <div className="destination-search">

      <form onSubmit={handleSearch} noValidate>

        <label htmlFor="destination-input">
          Destination
        </label>

        <input
          id="destination-input"
          value={query}
          onChange={handleQueryChange}
          placeholder="Enter destination"
          autoComplete="off"
          required
        />

        <button
          type="submit"
          className="primary-button"
          disabled={loading}
        >
          {loading ? (
            <LoaderCircle
              size={18}
              className="search-spinner"
            />
          ) : (
            <Search size={18} />
          )}

          {loading ? "Searching..." : "Search destination"}
        </button>

      </form>

      {loading && (
        <p className="route-helper" role="status">
          Searching for matching destinations.
          Edit the search to cancel.
        </p>
      )}

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {results.length > 0 && (
        <div className="search-results">

          <small>
            {results.length} matching
            {results.length === 1 ? " destination" : " destinations"}
          </small>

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

          <small>
            Search data: OpenStreetMap contributors
          </small>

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

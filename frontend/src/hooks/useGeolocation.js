import {
  useEffect,
  useMemo,
  useRef,
  useState
} from "react";

import {
  LOCATION_CONFIG,
  normalizeLocation,
  isValidLocation,
  isLocationFresh,
  isUsableStartLocation,
  hasLowAccuracy,
  getLocationErrorMessage
} from "../utils/location";

const DEFAULT_MAP_POSITION = [22.5726, 88.3639];


function stopAcquisition(session) {
  if (!session) return;

  clearTimeout(session.timer);

  if (session.watchId !== null) {
    session.provider.clearWatch(session.watchId);
  }
}


export default function useGeolocation(onExpire) {

  const [location, setLocation] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [acquisitionAccuracy, setAcquisitionAccuracy] =
    useState(null);

  const requestIdRef = useRef(0);
  const acquisitionRef = useRef(null);

  const located = location !== null;

  const position = useMemo(
    () => location
      ? [location.latitude, location.longitude]
      : DEFAULT_MAP_POSITION,
    [location]
  );


  useEffect(() => {
    return () => {
      requestIdRef.current += 1;

      const session = acquisitionRef.current;
      acquisitionRef.current = null;

      stopAcquisition(session);
    };
  }, []);


  useEffect(() => {
    if (!location || location.source === "manual") return;

    const requestId = requestIdRef.current;

    const remainingTime = Math.max(
      0,
      LOCATION_CONFIG.maxLocationAge -
        (Date.now() - location.timestamp) + 1
    );

    const timer = setTimeout(() => {

      if (requestId !== requestIdRef.current) return;

      setLocation(null);
      setError(
        "Location has expired. Refresh your current location."
      );

      onExpire?.();

    }, remainingTime);

    return () => clearTimeout(timer);

  }, [location, onExpire]);


  function setManualLocation(latitude, longitude) {

    const manualLocation = {
      latitude,
      longitude,
      accuracy: null,
      timestamp: Date.now(),
      source: "manual"
    };

    if (!isUsableStartLocation(manualLocation)) {
      return false;
    }

    requestIdRef.current += 1;

    const session = acquisitionRef.current;
    acquisitionRef.current = null;

    stopAcquisition(session);

    setLocation(manualLocation);
    setLoading(false);
    setError("");
    setAcquisitionAccuracy(null);

    return true;
  }


  function acceptEstimatedLocation() {

    const session = acquisitionRef.current;

    if (!session || !session.acceptBest) {
      return false;
    }

    return session.acceptBest();
  }


  function locate() {

    const requestId = ++requestIdRef.current;

    const previous = acquisitionRef.current;
    acquisitionRef.current = null;
    stopAcquisition(previous);

    setLocation(null);
    setError("");
    setAcquisitionAccuracy(null);

    if (!window.isSecureContext) {
      setLoading(false);
      setError("Location access requires HTTPS or localhost.");
      return;
    }

    if (!navigator.geolocation) {
      setLoading(false);
      setError("Geolocation is not supported.");
      return;
    }

    setLoading(true);

    const session = {
      provider: navigator.geolocation,
      watchId: null,
      timer: null,
      bestLocation: null,
      lastError: null
    };

    acquisitionRef.current = session;


    function isActive() {
      return (
        requestId === requestIdRef.current &&
        acquisitionRef.current === session
      );
    }


    function finish(result, message = "") {

      if (!isActive()) return;

      acquisitionRef.current = null;

      stopAcquisition(session);

      setLocation(result);
      setLoading(false);
      setAcquisitionAccuracy(null);
      setError(message);
    }


    function finishWithBestLocation() {

      if (!isActive()) return;

      if (isLocationFresh(session.bestLocation)) {
        finish(session.bestLocation);
        return;
      }

      finish(
        null,
        session.lastError ||
          `Unable to obtain a valid location within ${LOCATION_CONFIG.acquisitionTimeout / 1000} seconds.`
      );
    }


    session.acceptBest = () => {

      if (
        !isActive() ||
        !isLocationFresh(session.bestLocation)
      ) {
        return false;
      }

      finish(session.bestLocation);

      return true;
    };


    session.timer = setTimeout(
      finishWithBestLocation,
      LOCATION_CONFIG.acquisitionTimeout
    );


    try {

      const watchId = session.provider.watchPosition(

        (result) => {

          if (!isActive()) return;

          const candidate = normalizeLocation(result);

          if (
            !isValidLocation(candidate) ||
            !isLocationFresh(candidate)
          ) {
            return;
          }

          const best = session.bestLocation;

          if (
            !isLocationFresh(best) ||
            candidate.accuracy < best.accuracy ||
            (
              candidate.accuracy === best.accuracy &&
              candidate.timestamp > best.timestamp
            )
          ) {
            session.bestLocation = candidate;

            setAcquisitionAccuracy(candidate.accuracy);
          }

          if (
            session.bestLocation.accuracy <=
            LOCATION_CONFIG.targetAccuracy
          ) {
            finish(session.bestLocation);
          }
        },

        (locationError) => {

          if (!isActive()) return;

          const message = getLocationErrorMessage(
            locationError
          );

          if (locationError.code === 1) {
            finish(null, message);
            return;
          }

          session.lastError = message;
        },

        {
          enableHighAccuracy:
            LOCATION_CONFIG.enableHighAccuracy,

          timeout: LOCATION_CONFIG.timeout,

          maximumAge: LOCATION_CONFIG.maximumAge
        }
      );

      if (isActive()) {
        session.watchId = watchId;
      } else {
        session.provider.clearWatch(watchId);
      }

    } catch {

      finish(
        null,
        "Unable to start location monitoring."
      );
    }
  }


  return {
    position,
    location,
    located,
    loading,
    error,
    locate,
    acquisitionAccuracy,
    setManualLocation,
    acceptEstimatedLocation,
    lowAccuracy: hasLowAccuracy(location)
  };
}

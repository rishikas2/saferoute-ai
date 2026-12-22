import { useState } from "react";

export default function useGeolocation() {
  const [position, setPosition] = useState([22.5726, 88.3639]);
  const [located, setLocated] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  function locate() {
    setError("");

    if (!navigator.geolocation) {
      setError("Geolocation is not supported.");
      return;
    }

    setLoading(true);

    navigator.geolocation.getCurrentPosition(
      (result) => {
        setPosition([
          result.coords.latitude,
          result.coords.longitude
        ]);
        setLocated(true);
        setLoading(false);
      },
      (error) => {
        setError(error.message);
        setLoading(false);
      },
      {
        enableHighAccuracy: true,
        timeout: 15000,
        maximumAge: 0
      }
    );
  }

  return { position, located, loading, error, locate };
}

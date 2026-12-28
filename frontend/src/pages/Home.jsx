import SafetyScore, { SafetyComparison } from "../components/SafetyScore";

import { resolveConfirmedPin } from "../utils/locationSelection";

import RecentDestinations from "../components/RecentDestinations";

import {
  START_HISTORY_KEY,
  readRecentDestinations,
  saveRecentDestinations,
  addRecentDestination
} from "../utils/recentDestinations";

import JourneyLoader from "../components/JourneyLoader";
import "./MotionDesign.css";

import { useEffect as useScreenEffect } from "react";
import SplashScreen from "../components/SplashScreen";
import "./JourneyDesign.css";

import { createMapDestination } from "../utils/mapDestination";
import RouteActivityPanel from "../components/RouteActivityPanel";
import { DEFAULT_ACTIVITY_CATEGORIES } from "../utils/activity";
import { classifyLocationAccuracy } from "../utils/location";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  ShieldCheck,
  MapPin,
  LocateFixed,
  Info,
  Footprints,
  LoaderCircle
} from "lucide-react";

import MapView from "../components/MapView";
import LocationSearch from "../components/LocationSearch";
import RouteCard from "../components/RouteCard";
import useGeolocation from "../hooks/useGeolocation";
import { isUsableStartLocation } from "../utils/location";
import { checkHealth, getWalkingRoutes } from "../services/api";

const EMPTY_ROUTES = [];

export default function Home() {
  const [connected, setConnected] = useState(false);
  const [selectedDestination, setSelectedDestination] = useState(null);

  const [routes, setRoutes] = useState([]);
  const [safetyComparison, setSafetyComparison] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [routeLoading, setRouteLoading] = useState(false);
  const [routeError, setRouteError] = useState("");

  const requestRef = useRef(null);
  const mapPanelRef = useRef(null);
  const [pickingStart, setPickingStart] = useState(false);

  const clearRoutes = useCallback(() => {
    requestRef.current?.abort();
    requestRef.current = null;

    setRoutes([]);
    setSafetyComparison(null);
    setSelectedRouteId(null);
    setRouteError("");
    setRouteLoading(false);
  }, []);

  const {
    position,
    location,
    located,
    loading,
    error,
    locate,
    acquisitionAccuracy,
    setManualLocation,
    acceptEstimatedLocation
  } = useGeolocation(clearRoutes);

  const accuracyQuality = classifyLocationAccuracy(
    location?.accuracy
  );


  useEffect(() => {
    checkHealth()
      .then((data) => setConnected(data.status === "healthy"))
      .catch(() => setConnected(false));
  }, []);

  useEffect(() => {
    return () => requestRef.current?.abort();
  }, []);



  function handleDestination(destination) {
    clearRoutes();
    setSelectedDestination(destination);
  }

  function toggleManualSelection() {
    if (pickingStart) {
      setPickingStart(false);
      return;
    }

    clearRoutes();
    setPickingStart(true);

    mapPanelRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "nearest"
    });
  }

  function handleManualStart(latitude, longitude) {
    if (setManualLocation(latitude, longitude)) {
      clearRoutes();
      setPickingStart(false);
    }
  }

  function handleLocate() {
    setPickingStart(false);
    clearRoutes();
    locate();
  }

  async function findRoutes() {
    if (!located || !selectedDestination || loading || routeLoading || pickingStart) return;

    if (!isUsableStartLocation(location)) {
      clearRoutes();
      setRouteError(
        "Refresh your current location before calculating routes."
      );
      return;
    }

    clearRoutes();

    const controller = new AbortController();
    requestRef.current = controller;

    setRouteLoading(true);

    try {
      const data = await getWalkingRoutes(
        position,
        selectedDestination,
        controller.signal
      );

      if (controller.signal.aborted) return;

      if (!isUsableStartLocation(location)) {
        setRouteError(
          "Location expired while calculating routes. Please refresh."
        );
        return;
      }

      if (!data.routes?.length) {
        throw new Error("No walking routes were found.");
      }

      setRoutes(data.routes);
      setSafetyComparison(data.safety_comparison || null);
      setSelectedRouteId(data.routes[0].id);
      setShowRoutes(true);

    } catch (err) {
      if (!controller.signal.aborted) {
        setRouteError(
          err.message || "Unable to calculate walking routes."
        );
      }
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;
        setRouteLoading(false);
      }
    }
  }




  const [activityCategories, setActivityCategories] = useState(
    DEFAULT_ACTIVITY_CATEGORIES
  );

  const selectedSafety = routes.find(
    (route) => route.id === selectedRouteId
  )?.safety_assessment;

  const selectedActivity = routes.find(
    (route) => route.id === selectedRouteId
  )?.activity;

  function toggleActivityCategory(category) {

    setActivityCategories((previous) =>
      previous.includes(category)
        ? previous.filter((item) => item !== category)
        : [...previous, category]
    );

  }


  const [pickingDestination, setPickingDestination] = useState(false);

  function toggleDestinationSelection() {

    if (pickingStart || loading || routeLoading) return;

    if (!pickingDestination) {

      mapPanelRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start"
      });

    }

    setPickingDestination((previous) => !previous);
  }

  function handleMapDestination(lat, lon, place) {

    const destination = place || createMapDestination(lat, lon);

    selectRecentDestination(destination);

    setPickingDestination(false);

  }



  const [recentDestinations, setRecentDestinations] = useState(
    readRecentDestinations
  );

  useScreenEffect(() => {

    saveRecentDestinations(recentDestinations);

  }, [recentDestinations]);

  function selectRecentDestination(destination) {

    handleDestination(destination);

    setRecentDestinations((previous) =>
      addRecentDestination(previous, destination)
    );

  }


  const [recentStarts, setRecentStarts] = useState(
    () => readRecentDestinations(START_HISTORY_KEY)
  );

  const [confirmedStart, setConfirmedStart] = useState(null);

  const [pickerSeed, setPickerSeed] = useState(null);

  const [pinLabel, setPinLabel] = useState("");

  const [pinResolving, setPinResolving] = useState(false);

  const pinRequestRef = useRef(0);


  useScreenEffect(() => {

    saveRecentDestinations(
      recentStarts,
      START_HISTORY_KEY
    );

  }, [recentStarts]);


  function openLocationPicker(kind, seed = null) {

    if (
      loading ||
      routeLoading ||
      pickingStart ||
      pickingDestination
    ) return;

    setPickerSeed(seed);

    setPinLabel("");

    if (kind === "start") {

      toggleManualSelection();

    } else {

      toggleDestinationSelection();

    }

  }


  function cancelLocationPicker() {

    pinRequestRef.current += 1;

    setPinResolving(false);
    setPickerSeed(null);
    setPinLabel("");

    if (pickingStart) {

      toggleManualSelection();

    } else if (pickingDestination) {

      toggleDestinationSelection();

    }

  }


  function selectRecentStart(place) {

    handleManualStart(
      place.latitude,
      place.longitude
    );

    setConfirmedStart(place);

    setRecentStarts(previous =>
      addRecentDestination(previous, place)
    );

  }


  async function confirmLocationPin(
    kind,
    latitude,
    longitude
  ) {

    if (pinResolving) return;

    const requestId = ++pinRequestRef.current;

    setPinResolving(true);

    try {

      const place = await resolveConfirmedPin({

        latitude,
        longitude,
        kind,

        seed: pickerSeed,

        customName: pinLabel

      });

      if (
        requestId !== pinRequestRef.current
      ) return;

      if (kind === "start") {

        selectRecentStart(place);

      } else {

        handleMapDestination(
          latitude,
          longitude,
          place
        );

      }

      setPickerSeed(null);
      setPinLabel("");

    } finally {

      if (
        requestId === pinRequestRef.current
      ) {

        setPinResolving(false);

      }

    }

  }

  const [showSplash, setShowSplash] = useState(true);

  const [showRoutes, setShowRoutes] = useState(false);

  const showRouteScreen =
    showRoutes && routes.length > 0;

  const pickingLocation =
    pickingStart || pickingDestination;

  const mapVisible =
    showRouteScreen || pickingLocation;

  useScreenEffect(() => {

    const timer = window.setTimeout(() => {
      setShowSplash(false);
    }, 1600);

    return () => window.clearTimeout(timer);

  }, []);

  useScreenEffect(() => {

    window.scrollTo(0, 0);

  }, [showRouteScreen, showSplash, pickingLocation]);




  return (

    <>

    <div
      className="sr-shell"
      inert={showSplash || routeLoading || undefined}
    >

      <header className="sr-header">

        <div className="sr-brand">

          <div className="sr-brand-icon">
            <ShieldCheck size={25} />
          </div>

          <div>
            <strong>SafeRoute AI</strong>
            <small>Every step matters.</small>
          </div>

        </div>

        <div className="sr-connection" role="status">

          <span
            className={
              connected
                ? "sr-online-dot"
                : "sr-offline-dot"
            }
          />

          {connected ? "Online" : "Offline"}

        </div>

      </header>

      <main
        className={
          showRouteScreen
            ? "sr-workspace sr-route-screen"
            : `sr-workspace sr-plan-screen${
                pickingLocation ? " sr-picking" : ""
              }`
        }
      >

        <aside className="sidebar sr-panel">

          {!showRouteScreen ? (

            <section className="sr-plan-content">

              <div className="sr-eyebrow">
                PLAN YOUR JOURNEY
              </div>

              <h2>Where are you going?</h2>

              <p className="muted">
                Explore walking routes and information
                that helps you make informed choices.
              </p>

              <div
                className="sr-location-form"
                aria-busy={loading}
              >

                {loading && (
                  <div className="sr-gps-loading" role="status">

                    <div className="sr-gps-pulse">
                      <LocateFixed size={22} />
                    </div>

                    <div>
                      <strong>Locating you...</strong>
                      <small>
                        Improving location accuracy
                      </small>
                    </div>

                  </div>
                )}


          <LocationSearch
            label="Starting location"
            selected={
              location?.source === "manual"
                ? confirmedStart
                : null
            }
            disabled={
              loading ||
              routeLoading ||
              pickingStart ||
              pickingDestination
            }
            onSelect={(place) =>
              openLocationPicker("start", place)
            }
          />

          <RecentDestinations
            heading="Recent starting points"
            destinations={recentStarts}
            onSelect={selectRecentStart}
            onClear={() => setRecentStarts([])}
            disabled={
              loading ||
              routeLoading ||
              pickingStart ||
              pickingDestination
            }
          />


          <div className="location-field">
            <MapPin size={18} />
            <span>
              {location?.source === "manual"
                ? (confirmedStart?.name || "Manually selected starting point")
                : located
                  ? "Current location detected"
                  : "Location not detected"}
            </span>
          </div>

          <button
            type="button"
            className="secondary-button"
            onClick={handleLocate}
            disabled={loading || pickingDestination}
          >
            <LocateFixed size={18} />
            {loading ? "Improving location..." : "Use my location"}
          </button>

          {error && <p className="error" role="alert">{error}</p>}

          {loading && (
            <p className="route-helper" role="status">
              {acquisitionAccuracy === null
                ? "Searching for your current location..."
                : `Best accuracy so far: ${Math.ceil(acquisitionAccuracy)} m`}
            </p>
          )}

          {loading && acquisitionAccuracy !== null && (
            <button
              type="button"
              className="secondary-button accept-location-button"
              onClick={acceptEstimatedLocation}
            >
              <MapPin size={18} />
              Use estimated location
            </button>
          )}

          {location?.source === "manual" && (
            <p className="route-helper" role="status">
              Using your selected starting point.
              This is not a live GPS location.
            </p>
          )}

          {location && location.source !== "manual" && (
            <div
              className={`location-quality quality-${accuracyQuality.level}`}
              role="status"
            >
              <div className="location-quality-heading">
                <span className="accuracy-indicator" />
                <strong>{accuracyQuality.label} accuracy</strong>
                <span>{Math.ceil(location.accuracy)} m</span>
              </div>

              <p>{accuracyQuality.message}</p>
            </div>
          )}

          <button
            type="button"
            className="secondary-button"
            onClick={() =>
              pickingStart
                ? cancelLocationPicker()
                : openLocationPicker(
                    "start",
                    location?.source === "manual"
                      ? confirmedStart
                      : null
                  )
            }
            disabled={loading || pickingDestination}
            aria-pressed={pickingStart}
          >
            <MapPin size={18} />
            {pickingStart
              ? "Cancel location selection"
              : "Choose starting point on map"}
          </button>

          {pickingStart && (
            <p className="route-helper" role="status">
              Move the map beneath the pin and confirm.
            </p>
          )}

          {!pickingDestination && (

          <LocationSearch
            label="Destination"
            selected={selectedDestination}
            disabled={
              loading ||
              routeLoading ||
              pickingStart ||
              pickingDestination
            }
            onSelect={(place) =>
              openLocationPicker("destination", place)
            }
          />

          )}

          {!pickingDestination && (

            <RecentDestinations
              destinations={recentDestinations}
              onSelect={selectRecentDestination}
              disabled={
                loading ||
                routeLoading ||
                pickingStart ||
                pickingDestination
              }
              onClear={() => setRecentDestinations([])}
            />

          )}



          <button
            type="button"
            className="secondary-button"
            onClick={() =>
              pickingDestination
                ? cancelLocationPicker()
                : openLocationPicker(
                    "destination",
                    selectedDestination
                  )
            }
            disabled={pickingStart || loading || routeLoading}
            aria-pressed={pickingDestination}
          >
            <MapPin size={18} />

            {pickingDestination
              ? "Cancel destination selection"
              : "Choose destination on map"}
          </button>

          {pickingDestination && (
            <p className="route-helper" role="status">
              Move the map beneath the pin and confirm.
            </p>
          )}

          <button
            type="button"
            className="find-route-button"
            onClick={findRoutes}
            disabled={
              !located ||
              !selectedDestination ||
              routeLoading ||
              loading ||
              pickingStart ||
              pickingDestination
            }
          >
            {routeLoading ? (
              <LoaderCircle size={18} className="spinner" />
            ) : (
              <Footprints size={18} />
            )}

            {routeLoading
              ? "Calculating walking routes..."
              : "Find Walking Routes"}
          </button>

          {!located && (
            <p className="route-helper">
              Detect your location or select a starting point on the map.
            </p>
          )}

          {located && !selectedDestination && (
            <p className="route-helper">
              Search for your destination or choose it on the map.
            </p>
          )}

          {routeError && (
            <div className="route-error" role="alert">
              {routeError}
            </div>
          )}

              </div>

              <div className="sr-tip">

                <ShieldCheck size={22} />

                <div>

                  <strong>Walk with more awareness</strong>

                  <p>
                    Compare route information and mapped
                    essential services before starting.
                  </p>

                </div>

              </div>

            </section>

          ) : (

            <section className="sr-route-content">

              <button
                type="button"
                className="sr-back-button"
                onClick={() => setShowRoutes(false)}
              >
                &larr; Edit locations
              </button>

              <div className="sr-eyebrow">
                YOUR JOURNEY
              </div>

              <h2>Choose your route</h2>

              <p className="muted">
                Compare available walking routes.
              </p>

              {routes.length > 0 && (
            <div className="route-options">
              <h3>
                {routes.length} Walking {routes.length === 1 ? "Route" : "Routes"}
              </h3>

              <p className="route-helper">
                Select a route to highlight it on the map.
              </p>

              <SafetyComparison
                comparison={safetyComparison}
                routes={routes}
              />

              {routes.map((route) => (
                <RouteCard
                  key={route.id}
                  route={route}
                  selected={selectedRouteId === route.id}
                  onSelect={() => setSelectedRouteId(route.id)}
                />
              ))}

              <p className="walking-route-attribution">
                Routing by OpenRouteService and OpenStreetMap contributors.
              </p>
            </div>
          )}

              <details className="sr-details">

                <summary>Safety assessment details</summary>

                <SafetyScore assessment={selectedSafety} />

              </details>

              <details className="sr-details">

                <summary>
                  Activity and essential services
                </summary>

                <RouteActivityPanel
            activity={selectedActivity}
            categories={activityCategories}
            onToggleCategory={toggleActivityCategory}
          />

              </details>

              <div className="disclaimer">
            <Info size={20} />
            <p>
              Safety information is advisory and does
              not guarantee personal safety.
            </p>
          </div>

            </section>

          )}

        </aside>

        <section
          className="map-panel"
          ref={mapPanelRef}
          aria-hidden={!mapVisible}
        >
          <MapView
            position={position}
            accuracy={location?.accuracy ?? null}
            manualStart={location?.source === "manual"}
            pickingStart={pickingStart}
            onPickStart={(lat, lon) =>
              confirmLocationPin("start", lat, lon)
            }
            pickingDestination={pickingDestination}
            onPickDestination={(lat, lon) =>
              confirmLocationPin("destination", lat, lon)
            }
            pickerSeed={pickerSeed}
            pinLabel={pinLabel}
            onPinLabelChange={setPinLabel}
            pinResolving={pinResolving}
            onCancelPick={cancelLocationPicker}
            located={located}
            destination={selectedDestination}
            routes={showRouteScreen ? routes : EMPTY_ROUTES}
            selectedRouteId={showRouteScreen ? selectedRouteId : null}
            onRouteSelect={setSelectedRouteId}
            activity={showRouteScreen ? selectedActivity : undefined}
            activityCategories={activityCategories}
          />
        </section>

      </main>

    </div>

    {showSplash && (
      <SplashScreen
        onContinue={() => setShowSplash(false)}
      />
    )}

    {routeLoading && (
      <JourneyLoader
        onCancel={() => requestRef.current?.abort()}
      />
    )}

    </>

  );

}

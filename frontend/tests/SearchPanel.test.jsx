// @vitest-environment jsdom

import {
  test,
  expect,
  vi,
  beforeEach,
  afterEach
} from "vitest";

import {
  render,
  screen,
  fireEvent,
  cleanup,
  act
} from "@testing-library/react";

import SearchPanel from "../src/components/SearchPanel";
import { searchDestination } from "../src/services/api";


vi.mock("../src/services/api", () => ({
  searchDestination: vi.fn()
}));


const destination = {
  id: 12345,
  name: "Victoria Memorial",
  display_name: "Victoria Memorial, Kolkata",
  latitude: 22.5449558,
  longitude: 88.3425545
};


function typeQuery(query) {
  fireEvent.change(
    screen.getByLabelText("Destination"),
    { target: { value: query } }
  );
}


function submitSearch() {
  fireEvent.click(
    screen.getByRole("button", {
      name: "Search destination"
    })
  );
}


beforeEach(() => {
  searchDestination.mockReset();
});


afterEach(() => {
  cleanup();
});


test("Typing does not automatically contact Nominatim", () => {

  render(
    <SearchPanel selected={null} onSelect={vi.fn()} />
  );

  typeQuery("Victoria Memorial");

  expect(searchDestination).not.toHaveBeenCalled();
});


test("Search and select a valid destination", async () => {

  const onSelect = vi.fn();

  searchDestination.mockResolvedValue({
    results: [destination]
  });

  render(
    <SearchPanel selected={null} onSelect={onSelect} />
  );

  typeQuery("Victoria Memorial");
  submitSearch();

  const result = await screen.findByRole("button", {
    name: /Victoria Memorial/
  });

  fireEvent.click(result);

  expect(onSelect).toHaveBeenLastCalledWith(destination);
});


test("Editing search invalidates selected destination", () => {

  const onSelect = vi.fn();

  render(
    <SearchPanel
      selected={destination}
      onSelect={onSelect}
    />
  );

  typeQuery("Howrah Bridge");

  expect(onSelect).toHaveBeenLastCalledWith(null);
});


test("Cancel obsolete requests and ignore their responses", async () => {

  let resolveOld;

  searchDestination.mockImplementationOnce(
    () => new Promise((resolve) => {
      resolveOld = resolve;
    })
  );

  const newDestination = {
    ...destination,
    id: 67890,
    name: "Howrah Bridge",
    display_name: "Howrah Bridge, Kolkata"
  };

  searchDestination.mockResolvedValueOnce({
    results: [newDestination]
  });

  render(
    <SearchPanel selected={null} onSelect={vi.fn()} />
  );

  typeQuery("Victoria Memorial");
  submitSearch();

  const oldSignal =
    searchDestination.mock.calls[0][1];

  typeQuery("Howrah Bridge");

  expect(oldSignal.aborted).toBe(true);

  submitSearch();

  await screen.findByRole("button", {
    name: /Howrah Bridge/
  });

  await act(async () => {
    resolveOld({ results: [destination] });
  });

  expect(screen.queryByRole("button", {
    name: /Victoria Memorial/
  })).toBeNull();

  expect(screen.getByRole("button", {
    name: /Howrah Bridge/
  })).toBeTruthy();
});


test("Display message when no destinations are found", async () => {

  searchDestination.mockResolvedValue({
    results: []
  });

  render(
    <SearchPanel selected={null} onSelect={vi.fn()} />
  );

  typeQuery("Unknown destination");
  submitSearch();

  const alert = await screen.findByRole("alert");

  expect(alert.textContent).toContain(
    "No destinations found"
  );
});


test("Display provider failure message", async () => {

  searchDestination.mockRejectedValue(
    new Error("Geocoding service unavailable.")
  );

  render(
    <SearchPanel selected={null} onSelect={vi.fn()} />
  );

  typeQuery("Victoria Memorial");
  submitSearch();

  const alert = await screen.findByRole("alert");

  expect(alert.textContent).toContain(
    "Geocoding service unavailable."
  );
});


test("Reject invalid search input without API request", () => {

  render(
    <SearchPanel selected={null} onSelect={vi.fn()} />
  );

  typeQuery("ab");
  submitSearch();

  expect(searchDestination).not.toHaveBeenCalled();

  expect(
    screen.getByRole("alert").textContent
  ).toContain("at least three characters");
});

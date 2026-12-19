"use client";
import Link from "next/link";
import { useState, useEffect, FormEvent } from "react";
import "./operator.css";

type Details = {
  name: string;
  lat: number;
  lon: number;
  vehicle: string;
  capacity: number;
  price: number;
  hours: { start: string; end: string } | null;
  evidence: string;
  reason?: string;
};
type Slot = {
  id: string;
  start: string;
  allocation: number;
  taken: number;
  valid: boolean;
  tickets: { reference: string; arrived: boolean }[];
};
type Desk = {
  email: string;
  admin: boolean;
  sites: { id: string; status: string; details: Details; windows: Slot[] }[];
  pending: { id: string; email: string; details: Details }[];
};
const root = "/api/v1/operators";
async function api(path = "", body?: unknown) {
  const response = await fetch(
    path === "register" ? "/api/v1/auth/register" : root + path,
    body === undefined
      ? { cache: "no-store" }
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (response.status === 401 && !path) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok || !data)
    throw Error(
      data?.error?.message || "Service unavailable. Try again shortly.",
    );
  return data;
}
function info(d: Details) {
  return (
    <p>
      {d.vehicle === "car" ? "Car" : "Two-wheeler"} · {d.capacity} spaces · ₹
      {d.price}/hour ·{" "}
      {d.hours
        ? d.hours.start + " – " + d.hours.end + " IST daily"
        : "24 hours"}{" "}
      ·{" "}
      <a
        href={
          "https://www.google.com/maps/search/?api=1&query=" +
          d.lat +
          "," +
          d.lon
        }
        target="_blank"
        rel="noreferrer"
      >
        Entrance ↗
      </a>
    </p>
  );
}
export default function Operator() {
  const [desk, setDesk] = useState<Desk | null>(null),
    [busy, setBusy] = useState(true),
    [message, setMessage] = useState(""),
    [signup, setSignup] = useState(false),
    [always, setAlways] = useState(false);
  useEffect(() => {
    api()
      .then(setDesk)
      .catch((e) => setMessage(e.message))
      .finally(() => setBusy(false));
  }, []);
  async function run(action: () => Promise<unknown>, success = "Saved") {
    setBusy(true);
    setMessage("");
    try {
      await action();
      setDesk(await api());
      setMessage(success);
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function submit(
    action: (d: Record<string, string>) => Promise<unknown>,
    success?: string,
  ) {
    return (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      const data = Object.fromEntries(
        new FormData(event.currentTarget),
      ) as Record<string, string>;
      void run(() => action(data), success);
    };
  }
  return (
    <main className="op">
      <header>
        <Link href="/">FindMyPark</Link>
        <Link href="/map">Driver map ↗</Link>
        {desk && (
          <button
            disabled={busy}
            onClick={() => run(() => api("/logout", {}), "Signed out")}
          >
            Sign out
          </button>
        )}
      </header>
      <div className="opHero">
        <span>NAGPUR　 /　 OPERATOR DESK</span>
        <h1>{desk ? "Your parking areas" : "List your parking area"}</h1>
        <p>
          {desk
            ? desk.email
            : "Set your hourly rate, release spaces for booking and check drivers in at the gate."}
        </p>
      </div>
      {busy && <p role="status">Connecting…</p>}
      {message && <div role="status">{message}</div>}
      <fieldset disabled={busy}>
        {!desk ? (
          <section className="opAuth">
            <h2>{signup ? "Create operator account" : "Operator sign in"}</h2>
            <form
              onSubmit={submit(async (d) => {
                if (signup) await api("register", d);
                await api("/login", d);
              }, "Welcome to your dashboard")}
            >
              <label>
                Work email
                <input
                  type="email"
                  name="email"
                  required
                  autoComplete="email"
                />
              </label>
              <label>
                Password · 12 characters minimum
                <input
                  name="password"
                  type="password"
                  minLength={12}
                  maxLength={128}
                  required
                  autoComplete={signup ? "new-password" : "current-password"}
                />
              </label>
              <button className="primary">
                {signup ? "Create account" : "Sign in"}
              </button>
              <button
                type="button"
                onClick={() => {
                  setSignup(!signup);
                  setMessage("");
                }}
              >
                {signup ? "Use existing account" : "Register as an owner"}
              </button>
            </form>
          </section>
        ) : (
          <>
            <div className="opRow">
              <strong>
                {desk.sites.length} areas ·{" "}
                {desk.sites
                  .flatMap((s) => s.windows)
                  .reduce((n, w) => n + w.taken, 0)}{" "}
                current and upcoming bookings
              </strong>
              <button onClick={() => run(async () => {}, "Bookings refreshed")}>
                Refresh bookings
              </button>
            </div>
            {desk.admin && (
              <section>
                <h2>Review applications ({desk.pending.length})</h2>
                {desk.pending.map((s) => (
                  <article key={s.id}>
                    <h3>{s.details.name}</h3>
                    {info(s.details)}
                    <p>
                      {s.email} · {s.details.evidence}
                    </p>
                    <form
                      onSubmit={submit((d) =>
                        api("/sites/" + s.id + "/review", {
                          approve: d.decision === "yes",
                          source: d.source,
                          until: d.until ? d.until + "T00:00:00+05:30" : null,
                        }),
                      )}
                    >
                      <label>
                        Decision
                        <select name="decision">
                          <option value="no">Decline</option>
                          <option value="yes">
                            I verified ownership, public access, hours, price
                            and capacity
                          </option>
                        </select>
                      </label>
                      <label>
                        Public evidence reference or decline reason
                        <input
                          name="source"
                          required
                          minLength={5}
                          maxLength={500}
                        />
                      </label>
                      <label>
                        Approval expires at midnight IST
                        <input type="date" name="until" />
                      </label>
                      <button>Submit review</button>
                    </form>
                  </article>
                ))}
              </section>
            )}
            {desk.sites.map((s) => {
              const path = "/sites/" + s.id,
                d = s.details;
              return (
                <section key={s.id}>
                  <span className="eyebrow">{s.status.toUpperCase()}</span>
                  <h2>{d.name}</h2>
                  {info(d)}
                  {s.status === "pending" ? (
                    <p>
                      Awaiting independent verification. Drivers cannot book
                      yet.
                    </p>
                  ) : s.status === "declined" ? (
                    <p>{d.reason}</p>
                  ) : (
                    <>
                      <form
                        className="opRow"
                        onSubmit={submit((v) =>
                          api(path + "/price", { price: +v.price }),
                        )}
                      >
                        <label>
                          Hourly rate (₹)
                          <input
                            name="price"
                            type="number"
                            required
                            min="0"
                            max="100000"
                            defaultValue={d.price}
                          />
                        </label>
                        <button>Update rate</button>
                      </form>
                      <h3>Release a one-hour slot</h3>
                      <p>
                        Choose a whole hour within 30 days. Hold these spaces
                        for FindMyPark drivers. Payment is collected on arrival.
                      </p>
                      <form
                        className="opRow"
                        onSubmit={submit(
                          (v) =>
                            api(path + "/hours", {
                              start: v.date + "T" + v.hour + ":00:00+05:30",
                              allocation: +v.count,
                              vehicle: d.vehicle,
                              operator_allotted: true,
                              proof: "Registered operator allocation " + s.id,
                            }),
                          "Booking hour published",
                        )}
                      >
                        <label>
                          Date
                          <input type="date" name="date" required />
                        </label>
                        <label>
                          Start (IST)
                          <select name="hour">
                            {Array.from({ length: 24 }, (_, i) =>
                              String(i).padStart(2, "0"),
                            ).map((h) => (
                              <option key={h} value={h}>
                                {h}:00
                              </option>
                            ))}
                          </select>
                        </label>
                        <label>
                          Spaces
                          <input
                            name="count"
                            type="number"
                            min="1"
                            max={d.capacity}
                            required
                          />
                        </label>
                        <button className="primary">Publish hour</button>
                      </form>
                      <h3>Bookings &amp; check-in</h3>
                      {!s.windows.length && <p>No active or upcoming hours.</p>}
                      {s.windows.map((w) => (
                        <article key={w.id}>
                          <strong>
                            {new Date(w.start).toLocaleString("en-IN", {
                              timeZone: "Asia/Kolkata",
                              dateStyle: "medium",
                              timeStyle: "short",
                            })}{" "}
                            IST
                          </strong>
                          <p>
                            {w.taken} booked · {w.allocation} allocated ·{" "}
                            {w.valid
                              ? w.allocation - w.taken + " unbooked"
                              : "Paused for review"}
                          </p>
                          {Date.parse(w.start) > Date.now() && (
                            <form
                              className="opRow"
                              onSubmit={submit((v) =>
                                api(path + "/hours/" + w.id, {
                                  allocation: +v.total,
                                }),
                              )}
                            >
                              <label>
                                Allocation (set to booked count to stop sales)
                                <input
                                  type="number"
                                  name="total"
                                  min={w.taken}
                                  max={d.capacity}
                                  defaultValue={w.allocation}
                                  required
                                />
                              </label>
                              <button>Save allocation</button>
                            </form>
                          )}
                          {w.tickets.map((t) => (
                            <p className="opRow" key={t.reference}>
                              <code>{t.reference}</code>
                              {t.arrived ? (
                                "Checked in"
                              ) : (
                                <button
                                  onClick={() => {
                                    if (
                                      confirm(
                                        "Does the driver’s reference match " +
                                          t.reference +
                                          "?",
                                      )
                                    )
                                      void run(
                                        () =>
                                          api(
                                            path + "/checkin/" + t.reference,
                                            {},
                                          ),
                                        "Driver checked in",
                                      );
                                  }}
                                >
                                  Check in during booked hour
                                </button>
                              )}
                            </p>
                          ))}
                        </article>
                      ))}
                    </>
                  )}
                </section>
              );
            })}
            <section>
              <h2>Add a parking area</h2>
              <p>
                For public parking in Nagpur. Submit one vehicle category per
                area. We review your authority to operate before bookings open.
              </p>
              <form
                onSubmit={submit(
                  (v) =>
                    api("/sites", {
                      name: v.name,
                      lat: +v.lat,
                      lon: +v.lon,
                      capacity: +v.capacity,
                      vehicle: v.vehicle,
                      price: +v.price,
                      evidence: v.evidence,
                      hours: always ? null : { start: v.open, end: v.close },
                    }),
                  "Submitted for review",
                )}
              >
                <label>
                  Parking area name
                  <input required name="name" minLength={3} maxLength={160} />
                </label>
                <div className="form-grid">
                  <label>
                    Entrance latitude
                    <input
                      required
                      name="lat"
                      type="number"
                      step="any"
                      min="20.9"
                      max="21.4"
                    />
                  </label>
                  <label>
                    Entrance longitude
                    <input
                      required
                      name="lon"
                      type="number"
                      step="any"
                      min="78.8"
                      max="79.4"
                    />
                  </label>
                  <label>
                    Vehicle
                    <select name="vehicle">
                      <option value="car">Car</option>
                      <option value="two_wheeler">Two-wheeler</option>
                    </select>
                  </label>
                  <label>
                    Physical capacity
                    <input
                      required
                      type="number"
                      name="capacity"
                      min="1"
                      max="10000"
                    />
                  </label>
                  <label>
                    Hourly price (₹) · 0 for free
                    <input
                      required
                      type="number"
                      name="price"
                      min="0"
                      max="100000"
                    />
                  </label>
                  <label>
                    Daily schedule
                    <select
                      value={always ? "all" : "hours"}
                      onChange={(e) => setAlways(e.target.value === "all")}
                    >
                      <option value="hours">Fixed hours</option>
                      <option value="all">Open 24 hours</option>
                    </select>
                  </label>
                  {!always && (
                    <>
                      <label>
                        Opens (IST)
                        <input type="time" required name="open" />
                      </label>
                      <label>
                        Closes (IST)
                        <input type="time" required name="close" />
                      </label>
                    </>
                  )}
                </div>
                <label>
                  Operator authorization and capacity evidence (public link or
                  permit reference)
                  <input
                    required
                    name="evidence"
                    minLength={8}
                    maxLength={500}
                  />
                </label>
                <button className="primary">Submit for verification</button>
              </form>
            </section>
          </>
        )}
      </fieldset>
    </main>
  );
}

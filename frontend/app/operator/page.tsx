"use client";
import Image from "next/image";
import BayReport from "../../components/BayReport";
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
  address?: string;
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
    [view, setView] = useState("Areas"),
    [area, setArea] = useState(""),
    [show, setShow] = useState(false),
    [always, setAlways] = useState(false);
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("register") === "1") setSignup(true);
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
      const updated = await api();
      setDesk(updated);
      if (!updated || success === "Submitted for review") {
        setView("Areas");
        setArea("");
        setAlways(false);
        setShow(false);
      }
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
  const slots = desk?.sites.flatMap((s) => s.windows) ?? [];
  const tickets = slots.flatMap((w) => w.tickets);
  const add = view === "Add area";
  return (
    <main className={desk ? "op owners" : "op owners entry"}>
      <header>
        <Link href="/">
          <Image
            src="/brand/logo-transparent.png"
            alt=""
            width={46}
            height={46}
            unoptimized
          />
          FindMyPark
        </Link>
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
      {busy && <div role="status">Connecting…</div>}
      {message && <div role="status">{message}</div>}
      <fieldset disabled={busy}>
        {!desk ? (
          <div className="welcome">
            <div className="scene">
              <span className="district">NAGPUR　 /　 OPERATOR DESK</span>
              <h1>
                Your parking area,
                <br />
                <em>your schedule.</em>
              </h1>
              <p>
                Set rates, release spaces by the hour and check drivers in at
                the gate.
              </p>
              <Image
                src="/brand/nagpur.svg"
                width={1000}
                height={415}
                unoptimized
                priority
                alt=""
              />
            </div>
            <section className="opAuth">
              <div className="authTabs">
                {["Sign in", "Register"].map((t, i) => (
                  <button
                    key={t}
                    aria-pressed={signup === Boolean(i)}
                    onClick={() => {
                      setSignup(Boolean(i));
                      setShow(false);
                      setMessage("");
                    }}
                  >
                    {t}
                  </button>
                ))}
              </div>
              <h2>{signup ? "Create an operator account" : "Welcome back"}</h2>
              <p>
                {signup
                  ? "Only list sites you are authorized to manage. An admin checks the address, entrance and permit before publication."
                  : "Sign in to manage your parking areas."}
              </p>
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
                  Password {signup && "· 12 characters minimum"}
                  <input
                    name="password"
                    type={show ? "text" : "password"}
                    minLength={12}
                    maxLength={128}
                    required
                    autoComplete={signup ? "new-password" : "current-password"}
                  />
                </label>
                <button
                  type="button"
                  className="reveal"
                  aria-pressed={show}
                  onClick={() => setShow(!show)}
                >
                  {show ? "Hide" : "Show"} password
                </button>
                <button className="primary">
                  {signup ? "Create account" : "Sign in"}
                </button>
              </form>
            </section>
          </div>
        ) : (
          <>
            <div className="ownerTitle">
              <div>
                <span className="district">NAGPUR　 /　 OPERATOR DESK</span>
                <h1>Parking overview</h1>
                <p>{desk.email}</p>
              </div>
              <button
                className="primary"
                onClick={() => setView(add ? "Areas" : "Add area")}
              >
                {add ? "← My areas" : "+ Add parking area"}
              </button>
            </div>
            <div className="metrics">
              {[
                ["Parking areas", desk.sites.length],
                [
                  "Awaiting review",
                  desk.sites.filter((s) => s.status === "pending").length,
                ],
                ["Active & upcoming bookings", tickets.length],
                ["Checked in", tickets.filter((t) => t.arrived).length],
              ].map(([label, n]) => (
                <div key={label}>
                  <span>{label}</span>
                  <strong>{n}</strong>
                </div>
              ))}
            </div>
            {!add && (
              <div className="opRow tools">
                <h2>My parking areas</h2>
                {desk.sites.length > 1 && (
                  <select
                    aria-label="Filter parking areas"
                    value={area}
                    onChange={(e) => setArea(e.target.value)}
                  >
                    <option value="">All areas</option>
                    {desk.sites.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.details.name}
                      </option>
                    ))}
                  </select>
                )}
                <button
                  onClick={() => run(async () => {}, "Bookings refreshed")}
                >
                  ↻ Refresh
                </button>
              </div>
            )}
            {!add && !desk.sites.length && (
              <section className="firstArea">
                <div>
                  <h2>List your first parking area</h2>
                  <p>
                    Have the entrance coordinates, space count and permission
                    reference ready. Once approved, you can publish booking
                    hours.
                  </p>
                  <button
                    className="primary"
                    onClick={() => setView("Add area")}
                  >
                    Get started →
                  </button>
                </div>
                <Image
                  src="/brand/nagpur.svg"
                  width={400}
                  height={166}
                  unoptimized
                  alt=""
                />
              </section>
            )}
            {!add && desk.admin && (
              <section>
                <h2>Review applications ({desk.pending.length})</h2>
                {desk.pending.map((s) => (
                  <article key={s.id}>
                    <h3>{s.details.name}</h3>
                    {info(s.details)}
                    <p>{s.details.address || "Address missing — request a new submission."}</p>
                    <a href={`https://www.google.com/maps/search/?api=1&query=${s.details.lat},${s.details.lon}`} target="_blank" rel="noreferrer">Check entrance ↗</a>
                    <p>
                      {s.email} · {s.details.evidence}
                    </p>
                    <form
                      onSubmit={submit((d) =>
                        api("/sites/" + s.id + "/review", {
                          location_verified: d.locationVerified === "on",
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
                          <option disabled={!s.details.address} value="yes">
                            I verified ownership, public access, hours, price
                            and capacity
                          </option>
                        </select>
                      </label>
                      <label>
                        <input type="checkbox" name="locationVerified" />
                        I independently checked the street address and entrance pin against the permit or a site visit. Required for approval only.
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
            {!add &&
              desk.sites
                .filter((s) => !area || area === s.id)
                .map((s) => {
                  const path = "/sites/" + s.id,
                    d = s.details;
                  return (
                    <section key={s.id}>
                      <span className={"state " + s.status}>
                        {s.status.toUpperCase()}
                      </span>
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
                                key={d.price}
                                type="number"
                                required
                                min="0"
                                max="100000"
                                defaultValue={d.price}
                              />
                            </label>
                            <button>Update rate</button>
                          </form>
                          <BayReport
                            capacity={d.capacity}
                            save={(body) =>
                              void run(
                                () => api(path + "/bays", body),
                                "Bay report saved",
                              )
                            }
                          />
                          <h3>Release a one-hour slot</h3>
                          <p>
                            Choose a whole hour within 30 days. Hold these
                            spaces for FindMyPark drivers. Payment is collected
                            on arrival.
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
                                  proof:
                                    "Registered operator allocation " + s.id,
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
                          {!s.windows.length && (
                            <p>No active or upcoming hours.</p>
                          )}
                          {s.windows.map((w) => (
                            <article className="hourCard" key={w.id}>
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
                                    Allocation (set to booked count to stop
                                    sales)
                                    <input
                                      type="number"
                                      name="total"
                                      key={w.allocation}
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
                                      disabled={
                                        !w.valid ||
                                        Date.parse(w.start) > Date.now()
                                      }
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
                                                path +
                                                  "/checkin/" +
                                                  t.reference,
                                                {},
                                              ),
                                            "Driver checked in",
                                          );
                                      }}
                                    >
                                      Check in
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
            {add && (
              <section key="create">
                <h2>Add a parking area</h2>
                <p>
                  For public parking in Nagpur. Submit one vehicle category per
                  area. We review your authority to operate before bookings
                  open.
                </p>
                <form
                  onSubmit={submit(
                    (v) =>
                      api("/sites", {
                        name: v.name,
                        address: v.address.trim(),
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
                  <label>
                    Full parking entrance address
                    <input required name="address" minLength={12} maxLength={250} placeholder="Street, locality, Nagpur, PIN code" />
                  </label>
                  <p>Use the actual entrance and provide a permit or public record for this site. False listings can be declined.</p>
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
            )}
          </>
        )}
      </fieldset>
    </main>
  );
}

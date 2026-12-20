"use client";
import Lanes from "./Lanes";
import BayReport from "../../components/BayReport";
import Link from "next/link";
import { useState, useEffect, FormEvent } from "react";
import Inventory from "./Inventory";
import "../operator/operator.css";
type Site = {
  windows?: {
    id: string;
    start: string;
    allocation: number;
    taken: number;
    valid: boolean;
  }[];
  id: string;
  email: string;
  zone: string | null;
  status: string;
  details: {
    name: string;
    vehicle: string;
    capacity: number;
    lat: number;
    lon: number;
    price: number;
    hours: { start: string; end: string } | null;
    address?: string;
    evidence: string;
    reason?: string;
  };
};
type Ticket = {
  reference: string;
  name: string;
  zone: string;
  vehicle: string;
  start: string;
  charge: string;
  status: string;
  arrival: string | null;
  valid: boolean;
};
type Desk = { email: string; sites: Site[]; bookings: Ticket[] };
async function api(path: string, body?: unknown) {
  const r = await fetch("/api/v1/admin/" + path, {
    method: body === null ? "DELETE" : body ? "POST" : "GET",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (path === "desk" && [401, 403].includes(r.status)) return null;
  const b = await r.json();
  if (!r.ok) throw Error(b.error?.message || "Could not complete request");
  return b;
}
export default function Admin() {
  const [laneRefresh, refreshLanes] = useState(0);
  const [desk, setDesk] = useState<Desk | null>(null),
    [tab, setTab] = useState("Applications"),
    [msg, setMsg] = useState(""),
    [busy, setBusy] = useState(true),
    [search, setSearch] = useState(""),
    [filter, setFilter] = useState("all");
  useEffect(() => {
    api("desk")
      .then(setDesk)
      .catch(() => setMsg("Could not reach the API. Please retry."))
      .finally(() => setBusy(false));
  }, []);
  async function act(path: string, body?: unknown) {
    setBusy(true);
    setMsg("");
    try {
      if (path) await api(path, body);
      if ((path === "session" && body === null) || path === "password") {
        setDesk(null);
        setSearch("");
        setTab("Applications");
        setMsg(
          path === "password"
            ? "Password changed. Sign in again."
            : "Signed out.",
        );
        return;
      }
      const data = await api("desk");
      setDesk(data);
      setMsg(
        data
          ? path === "direct"
            ? "Parking area published. Manage its booking hours below."
            : "Updated just now"
          : "Please sign in again.",
      );
    } catch (e) {
      setMsg((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function form(fn: (v: Record<string, string>) => void) {
    return (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      fn(
        Object.fromEntries(new FormData(e.currentTarget)) as Record<
          string,
          string
        >,
      );
    };
  }
  const tickets =
    desk?.bookings.filter(
      (t) =>
        (filter === "all" || t.status === filter) &&
        [t.name, t.reference, desk.sites.find((s) => s.zone === t.zone)?.email]
          .join(" ")
          .toLowerCase()
          .includes(search.trim().toLowerCase()),
    ) || [];
  return (
    <div className="op">
      <header>
        <Link href="/">FindMyPark</Link>
        <Link href="/map">Driver map ↗</Link>
        {desk && (
          <button disabled={busy} onClick={() => act("session", null)}>
            Sign out
          </button>
        )}
      </header>
      <div className="opHero">
        <span>ADMINISTRATION　 /　 NAGPUR</span>
        <h1>Parking operations</h1>
        <p>
          {desk
            ? desk.email
            : "Review parking operators and manage reservations across all sites."}
        </p>
      </div>
      {busy && <p role="status">Connecting…</p>}
      {msg && <div role="status">{msg}</div>}
      <fieldset disabled={busy}>
        {!desk ? (
          <section className="opAuth">
            <h2>Administrator sign in</h2>
            <form onSubmit={form((v) => act("session", v))}>
              <label>
                Email
                <input
                  type="email"
                  name="email"
                  required
                  autoComplete="username"
                />
              </label>
              <label>
                Password
                <input
                  type="password"
                  required
                  name="password"
                  autoComplete="current-password"
                />
              </label>
              <button className="primary">Open dashboard</button>
            </form>
          </section>
        ) : (
          <>
            <div className="opRow">
              {[
                "Applications",
                "Add parking",
                "Bookings",
                "Inventory",
                "Side lanes",
                "Security",
              ].map((t) => (
                <button
                  key={t}
                  aria-pressed={tab === t}
                  onClick={() => setTab(t)}
                >
                  {t}
                </button>
              ))}
              <button onClick={() => tab === "Side lanes" ? refreshLanes(n => n + 1) : act("")}>Refresh ↻</button>
            </div>
            {tab === "Side lanes" && <Lanes key={laneRefresh} api={api} />}
            {tab === "Add parking" && (
              <Direct key={desk.sites.length} sites={desk.sites} act={act} />
            )}
            {tab === "Applications" && (
              <section>
                <h2>Owners &amp; parking areas</h2>
                <p>
                  {desk.sites.filter((s) => s.status === "pending").length}{" "}
                  pending · {desk.sites.length} total applications
                </p>
                {!desk.sites.length && (
                  <p>
                    Share the{" "}
                    <Link href="/operator">operator registration page</Link>{" "}
                    with parking owners to receive applications.
                  </p>
                )}
                {[...desk.sites]
                  .sort(
                    (a, b) =>
                      Number(b.status === "pending") -
                      Number(a.status === "pending"),
                  )
                  .map(({ id, email, details: d, status }) => (
                    <article key={id}>
                      <strong className="eyebrow">
                        {status.toUpperCase()}
                      </strong>
                      <h3>{d.name}</h3>
                      <p>
                        {email} · {d.vehicle.replace("_", " ")} · {d.capacity}{" "}
                        spaces · ₹{d.price}/hour
                      </p>
                      <p>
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
                          Check entrance ↗
                        </a>
                      </p>
                      <p>{d.address || (status === "pending" ? "Address missing — request a new submission." : "")}</p>
                      <p>Submitted evidence — {d.evidence}</p>
                      {d.reason && <p>{d.reason}</p>}
                      {status === "pending" && (
                        <form
                          onSubmit={form((v) => {
                            if (v.decision === "approve" && !v.locationVerified) {
                              setMsg("Check the entrance and address before approving this site.");
                              return;
                            }
                            if (v.decision === "approve" && !v.expiry) {
                              setMsg("Enter the approval expiry date.");
                              return;
                            }
                            if (
                              confirm(
                                v.decision === "approve"
                                  ? "Approve this owner for " +
                                      d.name +
                                      " and publish the site?"
                                  : "Decline this application?",
                              )
                            )
                              void act("sites/" + id + "/review", {
                                location_verified: v.locationVerified === "on",
                                approve: v.decision === "approve",
                                source: v.source,
                                until: v.expiry
                                  ? v.expiry + "T00:00:00+05:30"
                                  : null,
                              });
                          })}
                        >
                          <label>
                            Decision
                            <select required name="decision" defaultValue="">
                              <option value="">Choose after review</option>
                              <option disabled={!d.address} value="approve">
                                I verified ownership, authorization, public
                                access, price, hours and capacity
                              </option>
                              <option value="decline">
                                Decline application
                              </option>
                            </select>
                          </label>
                          <label>
                            <input type="checkbox" name="locationVerified" />
                            I independently checked the street address and entrance pin against the permit or a site visit. Required for approval only.
                          </label>
                          <label>
                            Public source reference for approval or reason for
                            declining
                            <input
                              required
                              name="source"
                              minLength={5}
                              maxLength={500}
                            />
                          </label>
                          <label>
                            Approval expires at midnight IST
                            <input type="date" name="expiry" />
                          </label>
                          <button className="primary">Submit decision</button>
                        </form>
                      )}
                    </article>
                  ))}
              </section>
            )}
            {tab === "Bookings" && (
              <section>
                <h2>All bookings</h2>
                <div className="form-grid">
                  <label>
                    Search
                    <input
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      placeholder="Reference, area or operator"
                    />
                  </label>
                  <label>
                    Booking status
                    <select
                      value={filter}
                      onChange={(e) => setFilter(e.target.value)}
                    >
                      {["all", "upcoming", "active", "finished"].map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                    </select>
                  </label>
                </div>
                <p>
                  {tickets.length} matching reservations · Times shown in IST
                </p>
                {tickets.map((t) => (
                  <article key={t.reference}>
                    <strong>
                      {t.name} · {t.status}
                    </strong>
                    <p>
                      {new Date(t.start).toLocaleString("en-IN", {
                        timeZone: "Asia/Kolkata",
                      })}{" "}
                      · 1 hour · {t.vehicle.replace("_", " ")} · {t.charge}
                    </p>
                    <p>{t.reference}</p>
                    {!t.valid && (
                      <p>Eligibility changed. Check the inventory.</p>
                    )}
                    {t.arrival ? (
                      <strong>Checked in</strong>
                    ) : (
                      t.status !== "finished" && (
                        <button
                          onClick={() => {
                            const a =
                              t.status === "active" ? "checkin" : "cancel";
                            if (
                              confirm(
                                a === "cancel"
                                  ? "Cancel this reservation and release the space?"
                                  : "Does the driver’s reference match?",
                              )
                            )
                              void act(
                                "reservations/" + t.reference + "/" + a,
                                {},
                              );
                          }}
                        >
                          {t.status === "active"
                            ? "Check in"
                            : "Cancel booking"}
                        </button>
                      )
                    )}
                  </article>
                ))}
              </section>
            )}
            {tab === "Security" && (
              <section>
                <h2>Change password</h2>
                <form onSubmit={form((v) => act("password", v))}>
                  <label>
                    Current password
                    <input
                      name="current"
                      type="password"
                      required
                      autoComplete="current-password"
                    />
                  </label>
                  <label>
                    New password · minimum 12 characters
                    <input
                      name="password"
                      type="password"
                      minLength={12}
                      maxLength={128}
                      required
                      autoComplete="new-password"
                    />
                  </label>
                  <button className="primary">
                    Change password and end all sessions
                  </button>
                </form>
              </section>
            )}
          </>
        )}
      </fieldset>
      {desk && tab === "Inventory" && <Inventory />}
    </div>
  );
}

type Values = Record<string, string>;
function releaseData(v: Values) {
  return {
    start: v.date + "T" + v.hour + ":00:00+05:30",
    hours: +v.duration,
    spaces: +v.spaces,
    committed: true,
  };
}
function Hours({ capacity }: { capacity?: number }) {
  return (
    <>
      <p>
        Choose future hours within 30 days. Each hour is booked separately.
        Drivers pay on arrival.
      </p>
      <div className="form-grid">
        <label>
          Date
          <input required type="date" name="date" />
        </label>
        <label>
          First hour (IST)
          <select required name="hour" defaultValue="">
            <option value="">Select hour</option>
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
          Consecutive hours
          <input
            name="duration"
            required
            type="number"
            min="1"
            max="24"
            defaultValue="1"
          />
        </label>
        <label>
          Bookable spaces per hour
          <input
            name="spaces"
            required
            type="number"
            min="1"
            max={capacity || 10000}
          />
        </label>
      </div>
      <label>
        <input
          style={{ display: "inline", width: "auto" }}
          type="checkbox"
          required
        />{" "}
        These spaces are reserved for FindMyPark bookings.
      </label>
    </>
  );
}
function Direct({
  sites,
  act,
}: {
  sites: Site[];
  act: (path: string, body: unknown) => Promise<void>;
}) {
  const [always, setAlways] = useState(false),
    [enabled, setEnabled] = useState(true);
  function save(fn: (v: Values) => Promise<void>) {
    return (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      void fn(Object.fromEntries(new FormData(e.currentTarget)) as Values);
    };
  }
  return (
    <>
      <section>
        <h2>Add parking directly</h2>
        <p>
          Publish a public area in Nagpur under your admin account. No operator
          registration is required.
        </p>
        <form
          onSubmit={save((v) =>
            act("direct", {
              area: {
                name: v.name,
                lat: +v.lat,
                lon: +v.lon,
                capacity: +v.capacity,
                vehicle: v.vehicle,
                price: +v.price,
                evidence: v.evidence,
                hours: always ? null : { start: v.open, end: v.close },
              },
              until: v.expiry + "T00:00:00+05:30",
              verified: true,
              release: enabled ? releaseData(v) : null,
            }),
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
              <input required type="number" name="price" min="0" max="100000" />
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
            Operator authorization and capacity evidence (public link or permit
            reference)
            <input required name="evidence" minLength={8} maxLength={500} />
          </label>

          <label>
            Authorization expires at midnight IST
            <input name="expiry" type="date" required />
          </label>
          <label>
            <input
              type="checkbox"
              style={{ display: "inline", width: "auto" }}
              required
            />{" "}
            I verified public access, capacity, hours, rates and authority to
            offer parking here.
          </label>
          <label>
            <input
              type="checkbox"
              style={{ display: "inline", width: "auto" }}
              checked={enabled}
              onChange={(e) => setEnabled(e.target.checked)}
            />{" "}
            Enable bookings now
          </label>
          {enabled && <Hours />}
          <button className="primary">
            {enabled ? "Publish area and open bookings" : "Publish area only"}
          </button>
        </form>
      </section>
      <h2>My parking areas</h2>
      {!sites.some((s) => s.windows) && (
        <p>Areas you publish here will appear below.</p>
      )}
      {sites
        .filter((s) => s.windows)
        .map((s) => {
          const path = "direct/" + s.id,
            d = s.details;
          return (
            <section key={s.id}>
              <h2>{d.name}</h2>
              <p>
                {d.vehicle.replace("_", " ")} · {d.capacity} spaces · ₹{d.price}
                /hour
              </p>
              <form
                className="opRow"
                onSubmit={save((v) =>
                  act(path + "/price", { price: +v.price }),
                )}
              >
                <label>
                  Hourly rate (₹)
                  <input
                    key={d.price}
                    name="price"
                    type="number"
                    min="0"
                    max="100000"
                    required
                    defaultValue={d.price}
                  />
                </label>
                <button>Update price</button>
              </form>
              <BayReport
                capacity={d.capacity}
                save={(body) => void act(path + "/bays", body)}
              />
              <h3>Open more booking hours</h3>
              <form
                onSubmit={save((v) => act(path + "/hours", releaseData(v)))}
              >
                <Hours capacity={d.capacity} />
                <button className="primary">Publish hours</button>
              </form>
              <h3>Booking schedule</h3>
              <p>
                Reduce allocation to the booked count to pause sales. Raise it
                to reopen bookings.
              </p>
              {s.windows?.map((w) => (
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
                    {w.valid && Date.parse(w.start) > Date.now()
                      ? w.allocation - w.taken + " available"
                      : "Sales closed"}
                  </p>
                  {Date.parse(w.start) > Date.now() && (
                    <form
                      className="opRow"
                      onSubmit={save((v) =>
                        act(path + "/hours/" + w.id, { allocation: +v.total }),
                      )}
                    >
                      <label>
                        Total allocation
                        <input
                          key={w.allocation}
                          type="number"
                          required
                          name="total"
                          min={w.taken}
                          max={d.capacity}
                          defaultValue={w.allocation}
                        />
                      </label>
                      <button>Save slots</button>
                    </form>
                  )}
                </article>
              ))}
            </section>
          );
        })}
    </>
  );
}

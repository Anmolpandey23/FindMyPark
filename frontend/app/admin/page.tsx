"use client";
import Link from "next/link";
import { useState, useEffect, FormEvent } from "react";
import Inventory from "./Inventory";
import "../operator/operator.css";
type Site = {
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
      setMsg(data ? "Updated just now" : "Please sign in again.");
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
              {["Applications", "Bookings", "Inventory", "Security"].map(
                (t) => (
                  <button
                    key={t}
                    aria-pressed={tab === t}
                    onClick={() => setTab(t)}
                  >
                    {t}
                  </button>
                ),
              )}
              <button onClick={() => act("")}>Refresh ↻</button>
            </div>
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
                      <p>Submitted evidence — {d.evidence}</p>
                      {d.reason && <p>{d.reason}</p>}
                      {status === "pending" && (
                        <form
                          onSubmit={form((v) => {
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
                              <option value="approve">
                                I verified ownership, authorization, public
                                access, price, hours and capacity
                              </option>
                              <option value="decline">
                                Decline application
                              </option>
                            </select>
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

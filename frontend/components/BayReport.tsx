"use client";
export default function BayReport({
  capacity,
  save,
}: {
  capacity: number;
  save: (body: unknown) => void;
}) {
  const labels = (value: FormDataEntryValue | null) =>
    String(value || "")
      .split(/[,\s]+/)
      .filter(Boolean);
  return (
    <details>
      <summary>Report current bay occupancy</summary>
      <p>
        Count all {capacity} marked spaces now. Use physical bay labels only,
        separated by commas. Include the level for multi-storey parking. The map
        shows these reports for two minutes.
      </p>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const form = event.currentTarget,
            data = new FormData(form);
          const free = labels(data.get("free")),
            occupied = labels(data.get("occupied"));
          const all = [...free, ...occupied];
          if (
            all.length !== capacity ||
            new Set(all.map((x) => x.toLowerCase())).size !== capacity ||
            all.some((x) => !/^[A-Za-z0-9_-]{1,24}$/.test(x))
          ) {
            window.alert(
              "Enter each of the " +
                capacity +
                " labels once. Use letters, numbers, underscores or hyphens.",
            );
            return;
          }
          save({ free, occupied, observed: true });
          form.reset();
        }}
      >
        <label>
          Free bays
          <input name="free" placeholder="Bay labels only" />
        </label>
        <label>
          Occupied bays
          <input name="occupied" placeholder="Bay labels only" />
        </label>
        <label>
          <input
            type="checkbox"
            required
            style={{ width: "auto", display: "inline" }}
          />{" "}
          I checked every bay just now. The labels are public.
        </label>
        <button>Send current count</button>
      </form>
    </details>
  );
}

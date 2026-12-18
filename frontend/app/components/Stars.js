import { Star } from "./Icons";

export function Rating({ value, count }) {
  if (!count) return <span className="rating rating-none">Belum ada ulasan</span>;
  return (
    <span className="rating">
      <Star className="star on" width={14} height={14} />
      <b>{value.toFixed(1).replace(".", ",")}</b>
      <small>({count})</small>
    </span>
  );
}

export function StarPicker({ value, onChange, label = "Beri bintang" }) {
  return (
    <div className="star-picker" role="radiogroup" aria-label={label}>
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} bintang`}
          className={n <= value ? "on" : ""}
          onClick={() => onChange(n)}
        >
          <Star width={26} height={26} className={n <= value ? "star on" : "star"} />
        </button>
      ))}
    </div>
  );
}

export function StarsStatic({ value }) {
  return (
    <span className="stars-static" role="img" aria-label={`${value} dari 5 bintang`}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Star key={n} width={13} height={13} className={n <= value ? "star on" : "star"} />
      ))}
    </span>
  );
}

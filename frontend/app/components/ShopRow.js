import Link from "next/link";
import Cover from "./Cover";
import FavButton from "./FavButton";
import { FACILITY_ICONS, Clock } from "./Icons";
import { Rating } from "./Stars";
import { formatKm, priceLabel } from "../lib/geo";

export default function ShopRow({ shop, active, onHover }) {
  const km = formatKm(shop.jarak_km);
  return (
    <li
      id={`shop-${shop.id}`}
      className={`row ${active ? "is-active" : ""}`}
      onMouseEnter={() => onHover?.(shop.id)}
      onMouseLeave={() => onHover?.(null)}
    >
      <Link href={`/kopi/${shop.id}`} className="row-link">
        <Cover shop={shop} className="row-cover" />
        <div className="row-body">
          <h3 className="row-name">{shop.nama}</h3>
          <p className="row-area">{shop.area || shop.kota}{shop.area && shop.area !== shop.kota ? `, ${shop.kota}` : ""}</p>
          <div className="row-meta">
            <Rating value={shop.rating} count={shop.jumlah_ulasan} />
            <span className={`status ${shop.status_buka ? "open" : "closed"}`}>
              <Clock width={13} height={13} />
              {shop.jam_label}
            </span>
          </div>
          <div className="row-foot">
            <span className="price">{priceLabel(shop)}</span>
            <span className="facs-mini" aria-label="Fasilitas">
              {shop.fasilitas.map((f) => {
                const Icon = FACILITY_ICONS[f.slug];
                return Icon ? <Icon key={f.id} width={15} height={15} title={f.nama} /> : null;
              })}
            </span>
          </div>
        </div>
        <div className="row-dist" aria-label={km ? `Jarak ${km.value} ${km.unit}` : undefined}>
          {km ? (
            <>
              <b>{km.value}</b>
              <small>{km.unit}</small>
            </>
          ) : null}
        </div>
      </Link>
      <FavButton id={shop.id} className="row-fav" />
    </li>
  );
}

const base = {
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.9,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true,
};

const I = (children) => {
  const Icon = (p) => (
    <svg {...base} {...p}>
      {children}
    </svg>
  );
  return Icon;
};

// Path data as strings to avoid JSX parsing issues
const paths = {
  home: ["M3 11l9-8 9 8", "M5 10v10h5v-6h4v6h5V10"],
  mapIcon: ["M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z", "M9 4v14M15 6v14"],
  heart: ["M12 21s-8-5.2-8-11a4.5 4.5 0 018-2.8A4.5 4.5 0 0120 10c0 5.8-8 11-8 11z"],
  user: ["M4 21c0-4 3.6-6 8-6s8 2 8 6", "circle:12,8,4"],
  search: ["M21 21l-4.35-4.35", "circle:11,11,8"],
  pin: ["M12 22s7-6.5 7-12a7 7 0 10-14 0c0 5.5 7 12 7 12z", "circle:12,10,2.5"],
  clock: ["M12 7v5l3 2", "circle:12,12,9"],
  back: ["M19 12H5", "M12 19l-7-7 7-7"],
  star: ["M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"],
  locate: ["M12 2v3M12 19v3M2 12h3M19 12h3", "circle:12,12,3.5", "circle:12,12,8"],
  route: ["M8 19h7a3 3 0 000-6H9a3 3 0 010-6h7", "circle:6,19,2", "circle:18,5,2"],
  phone: ["M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z"],
  share: ["M8.2 10.8l7.6-3.6M8.2 13.2l7.6 3.6", "circle:6,12,2.5", "circle:18,6,2.5", "circle:18,18,2.5"],
  sliders: ["M4 7h10M18 7h2M4 17h2M10 17h10", "circle:16,7,2", "circle:8,17,2"],
  close: ["M6 6l12 12M18 6L6 18"],
  check: ["M5 12l4 4 10-10"],
  eye: ["M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z", "circle:12,12,3"],
  logout: ["M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4", "polyline:16 17 21 12 16 7", "line:21,12,9,12"],
  mapPin: ["M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10 10-4.5 10-10S17.5 2 12 2z", "circle:12,10,2.5"],
  alertCircle: ["M12 8v4M12 16h.01", "circle:12,12,10"],
  refreshCw: ["M21 12a9 9 0 00-9-9 9.75 9.75 0 00-6.74 2.74L3 8", "M3 3v5h5", "M3 12a9 9 0 009 9 9.75 9.75 0 006.74-2.74L21 16", "M21 21v-5h-5"],
  calendar: ["M3 10h18M8 3v4M16 3v4", "rect:3,5,18,16,2"],
  wifi: ["M2 9a15 15 0 0120 0M5 12.5a10 10 0 0114 0M8.5 16a5 5 0 017 0", "circle:12,19,1"],
  plug: ["M9 3v5M15 3v5M6 8h12v3a6 6 0 01-12 0z", "M12 17v4"],
  snow: ["M12 2v20M4 7l16 10M20 7L4 17M9 3l3 2 3-2M9 21l3-2 3 2"],
  car: ["M4 16v-4l2-5h12l2 5v4", "M3 16h18v3H3zM7 12h10"],
  mosque: ["M4 21V11l3-2v12M20 21V11l-3-2v12", "M8 21v-5a4 4 0 018 0v5M12 5V3M8 21h8"],
  tree: ["M12 22v-6", "M12 16c-4 0-6-2.5-6-5 0-2 1.3-3.3 3-3.6C9.3 5.3 10.5 4 12 4s2.7 1.3 3 3.4c1.7.3 3 1.6 3 3.6 0 2.5-2 5-6 5z"],
  store: ["M20 7l-8-4-8 4v10l8 4 8-4V7z", "M12 3v4M12 17v4"],
  clipboardList: ["M3 10h18", "M9 14h6", "M9 18h6", "rect:3,5,18,16,2"],
  menu: ["M3 12h18M3 6h18M3 18h18"],
  users: ["M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2", "circle:9,7,4", "M23 21v-2a4 4 0 00-3-3.87", "M16 3.13a4 4 0 010 7.75"],
  settings: ["M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42", "circle:12,12,3"],
  history: ["M12 6v6l4 2", "circle:12,12,10"],
  bell: ["M18 8A6 6 0 006 8c0 7-3 9-3 9h18s-3-2-3-9", "M13.73 21a2 2 0 01-3.46 0"],
  arrowLeft: ["M19 12H5", "polyline:12 19 5 12 12 5"],
  crown: ["M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l10-2.73z"],
  dollarSign: ["M12 1v22", "M17 5H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 000-7H17", "M12 5v14"],
  coffee: ["M10 2v2M14 2v2M5 8h14M5 8a2 2 0 012-2h10a2 2 0 012 2v10a2 2 0 01-2 2H7a2 2 0 01-2-2V8z", "M7 12h10", "M9 16h6"],
  fileText: ["M14 2v4a2 2 0 01-2 2h-4a2 2 0 01-2-2V2", "M16 2v20a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h12", "M8 12h8", "M8 16h5"],
  shield: ["M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"],
  trash2: ["M3 6h2M5 6h16", "M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"],
  edit: ["M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7", "M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"],
  plus: ["M12 5v14", "M5 12h14"],
  filter: ["polygon:22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"],
  chevronDown: ["polyline:6 9 12 15 18 9"],
  chevronUp: ["polyline:18 15 12 9 6 15"],
  download: ["M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4", "polyline:7 10 12 15 17 10", "line:12,15,12,3"],
  upload: ["M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4", "polyline:17 8 12 3 7 8", "line:12,3,12,15"],
  checkCircle: ["M22 11.08V12a10 10 0 11-5.93-9.14", "polyline:22 4 12 14.01 9 11.01"],
  xCircle: ["circle:12,12,10", "line:15,9,9,15", "line:9,9,15,15"],
  arrowUp: ["M12 19V5", "polyline:5 12 12 5 19 12"],
  arrowDown: ["M12 5v14", "polyline:19 12 12 19 5 12"],
  image: ["rect:3,3,18,18,2", "circle:8.5,8.5,1.5", "polyline:21 15 16 10 5 21"],
  utensils: ["M3 2v7c0 1.1.9 2 2 2h4a2 2 0 002-2V2", "M7 2v20", "M21 15V2a5 5 0 00-5-5H6a5 5 0 00-5 5v13"],
  tag: ["M20.59 13.41l-7.17 7.17a2 2 0 01-2.83 0L2 12V2h10l8.59 8.59a2 2 0 010 2.82z", "line:7,7,7.01,7.01"],
};

function createPath(pathStr, i) {
  if (pathStr.startsWith("circle:")) {
    const [_, cx, cy, r] = pathStr.split(",");
    const cxNum = parseFloat(cx);
    const cyNum = parseFloat(cy);
    const rNum = parseFloat(r);
    return <circle key={i} cx={isNaN(cxNum) ? 0 : cxNum} cy={isNaN(cyNum) ? 0 : cyNum} r={isNaN(rNum) ? 0 : rNum} />;
  }
  if (pathStr.startsWith("rect:")) {
    const [_, x, y, width, height, rx] = pathStr.split(",");
    const xNum = parseFloat(x);
    const yNum = parseFloat(y);
    const wNum = parseFloat(width);
    const hNum = parseFloat(height);
    const rxNum = parseFloat(rx);
    return (
      <rect
        key={i}
        x={isNaN(xNum) ? 0 : xNum}
        y={isNaN(yNum) ? 0 : yNum}
        width={isNaN(wNum) ? 0 : wNum}
        height={isNaN(hNum) ? 0 : hNum}
        rx={isNaN(rxNum) ? 0 : rxNum}
      />
    );
  }
  if (pathStr.startsWith("polyline:")) {
    const points = pathStr.slice(9).trim();
    return <polyline key={i} points={points} />;
  }
  if (pathStr.startsWith("line:")) {
    const [_, x1, y1, x2, y2] = pathStr.split(",");
    const x1Num = parseFloat(x1);
    const y1Num = parseFloat(y1);
    const x2Num = parseFloat(x2);
    const y2Num = parseFloat(y2);
    return (
      <line
        key={i}
        x1={isNaN(x1Num) ? 0 : x1Num}
        y1={isNaN(y1Num) ? 0 : y1Num}
        x2={isNaN(x2Num) ? 0 : x2Num}
        y2={isNaN(y2Num) ? 0 : y2Num}
      />
    );
  }
  if (pathStr.startsWith("polygon:")) {
    const points = pathStr.slice(8).trim();
    return <polygon key={i} points={points} />;
  }
  return <path key={i} d={pathStr} />;
}

function createIcon(pathArray) {
  return pathArray.map((p, i) => createPath(p, i));
}

export const Home = I(createIcon(paths.home));
export const MapIcon = I(createIcon(paths.mapIcon));
export const Heart = I(createIcon(paths.heart));
export const User = I(createIcon(paths.user));
export const Search = I(createIcon(paths.search));
export const Pin = I(createIcon(paths.pin));
export const Clock = I(createIcon(paths.clock));
export const Back = I(createIcon(paths.back));
export const Star = I(createIcon(paths.star));
export const Locate = I(createIcon(paths.locate));
export const Route = I(createIcon(paths.route));
export const Phone = I(createIcon(paths.phone));
export const Share = I(createIcon(paths.share));
export const Sliders = I(createIcon(paths.sliders));
export const Close = I(createIcon(paths.close));
export const Check = I(createIcon(paths.check));
export const Eye = I(createIcon(paths.eye));
export const Logout = I(createIcon(paths.logout));
export const MapPin = I(createIcon(paths.mapPin));
export const AlertCircle = I(createIcon(paths.alertCircle));
export const RefreshCw = I(createIcon(paths.refreshCw));

// fasilitas
export const Calendar = I(createIcon(paths.calendar));
export const Wifi = I(createIcon(paths.wifi));
export const Plug = I(createIcon(paths.plug));
export const Snow = I(createIcon(paths.snow));
export const Car = I(createIcon(paths.car));
export const Mosque = I(createIcon(paths.mosque));
export const Tree = I(createIcon(paths.tree));
export const Store = I(createIcon(paths.store));
export const ClipboardList = I(createIcon(paths.clipboardList));
export const Menu = I(createIcon(paths.menu));
export const Users = I(createIcon(paths.users));
export const Settings = I(createIcon(paths.settings));
export const History = I(createIcon(paths.history));
export const Bell = I(createIcon(paths.bell));
export const ArrowLeft = I(createIcon(paths.arrowLeft));
export const Crown = I(createIcon(paths.crown));
export const DollarSign = I(createIcon(paths.dollarSign));
export const Coffee = I(createIcon(paths.coffee));
export const FileText = I(createIcon(paths.fileText));
export const Shield = I(createIcon(paths.shield));
export const Trash2 = I(createIcon(paths.trash2));
export const Edit = I(createIcon(paths.edit));
export const Plus = I(createIcon(paths.plus));
export const Filter = I(createIcon(paths.filter));
export const ChevronDown = I(createIcon(paths.chevronDown));
export const ChevronUp = I(createIcon(paths.chevronUp));
export const Download = I(createIcon(paths.download));
export const Upload = I(createIcon(paths.upload));
export const CheckCircle = I(createIcon(paths.checkCircle));
export const XCircle = I(createIcon(paths.xCircle));
export const ArrowUp = I(createIcon(paths.arrowUp));
export const ArrowDown = I(createIcon(paths.arrowDown));
export const Image = I(createIcon(paths.image));
export const Utensils = I(createIcon(paths.utensils));
export const Tag = I(createIcon(paths.tag));

export const FACILITY_ICONS = {
  wifi: Wifi,
  colokan: Plug,
  ac: Snow,
  parkir: Car,
  mushola: Mosque,
  outdoor: Tree,
};
clean_content = '''const base = {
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

export const Home = I(<><path d="M3 11l9-8 9 8" /><path d="M5 10v10h5v-6h4v6h5V10" /></>);
export const MapIcon = I(<><path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z" /><path d="M9 4v14M15 6v14" /></>);
export const Heart = I(<path d="M12 21s-8-5.2-8-11a4.5 4.5 0 018-2.8A4.5 4.5 0 0120 10c0 5.8-8 11-8 11z" />);
export const User = I(<><circle cx="12" cy="8" r="4" /><path d="M4 21c0-4 3.6-6 8-6s8 2 8 6" /></>);
export const Search = I(<><circle cx="11" cy="11" r="8" /><line x1="21" y1="21" x2="16.65" y2="16.65" /></>);
export const Pin = I(<><path d="M12 22s7-6.5 7-12a7 7 0 10-14 0c0 5.5 7 12 7 12z" /><circle cx="12" cy="10" r="2.5" /></>);
export const Clock = I(<><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>);
export const Back = I(<path d="M19 12H5M12 19l-7-7 7-7" />);
export const Star = I(<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z" />);
export const Locate = I(<><circle cx="12" cy="12" r="3.5" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /><circle cx="12" cy="12" r="8" /></>);
export const Route = I(<><circle cx="6" cy="19" r="2" /><circle cx="18" cy="5" r="2" /><path d="M8 19h7a3 3 0 000-6H9a3 3 0 010-6h7" /></>);
export const Phone = I(<path d="M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z" />);
export const Share = I(<><circle cx="6" cy="12" r="2.5" /><circle cx="18" cy="6" r="2.5" /><circle cx="18" cy="18" r="2.5" /><path d="M8.2 10.8l7.6-3.6M8.2 13.2l7.6 3.6" /></>);
export const Sliders = I(<><path d="M4 7h10M18 7h2M4 17h2M10 17h10" /><circle cx="16" cy="7" r="2" /><circle cx="8" cy="17" r="2" /></>);
export const Close = I(<path d="M6 6l12 12M18 6L6 18" />);
export const Check = I(<path d="M5 12l4 4 10-10" />);
export const Eye = I(<><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" /><circle cx="12" cy="12" r="3" /></>);
export const Logout = I(<><path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4" /><polyline points="16 17 21 12 16 7" /> <line x1="21" y1="12" x2="9" y2="12" /></>);
export const MapPin = I(<><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10 10-4.5 10-10S17.5 2 12 2z" /><circle cx="12" cy="10" r="2.5" /></>);
export const AlertCircle = I(<><circle cx="12" cy="12" r="10" /><path d="M12 8v4M12 16h.01" /></>);
export const RefreshCw = I(<><path d="M21 12a9 9 0 00-9-9 9.75 9.75 0 00-6.74 2.74L3 8" /><path d="M3 3v5h5" /><path d="M3 12a9 9 0 009 9 9.75 9.75 0 006.74-2.74L21 16" /><path d="M21 21v-5h-5" /></>);

// fasilitas
export const Calendar = I(<><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /></>);
export const Wifi = I(<><path d="M2 9a15 15 0 0120 0M5 12.5a10 10 0 0114 0M8.5 16a5 5 0 017 0" /><circle cx="12" cy="19" r="1" /></>);
export const Plug = I(<><path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 01-12 0z" /><path d="M12 17v4" /></>);
export const Snow = I(<path d="M12 2v20M4 7l16 10M20 7L4 17M9 3l3 2 3-2M9 21l3-2 3 2" /></>);
export const Car = I(<><path d="M4 16v-4l2-5h12l2 5v4" /><path d="M3 16h18v3H3zM7 12h10" /></>);
export const Mosque = I(<><path d="M4 21V11l3-2v12M20 21V11l-3-2v12" /><path d="M8 21v-5a4 4 0 018 0v5M12 5V3M8 21h8" /></>);
export const Tree = I(<><path d="M12 22v-6" /><path d="M12 16c-4 0-6-2.5-6-5 0-2 1.3-3.3 3-3.6C9.3 5.3 10.5 4 12 4s2.7 1.3 3 3.4c1.7.3 3 1.6 3 3.6 0 2.5-2 5-6 5z" /></>);
export const Store = I(<><path d="M20 7l-8-4-8 4v10l8 4 8-4V7z" /><path d="M12 3v4M12 17v4" /></>);
export const ClipboardList = I(<><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18" /><path d="M9 14h6" /><path d="M9 18h6" /></>);
export const Menu = I(<><path d="M3 12h18M3 6h18M3 18h18" /></>);
export const Users = I(<><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M23 21v-2a4 4 0 00-3-3.87" /><path d="M16 3.13a4 4 0 010 7.75" /></>);
export const Settings = I(<><circle cx="12" cy="12" r="3" /><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42" /></>);
export const History = I(<><circle cx="12" cy="12" r="10" /><path d="M12 6v6l4 2" /></>);
export const Bell = I(<><path d="M18 8A6 6 0 006 8c0 7-3 9-3 9h18s-3-2-3-9" /><path d="M13.73 21a2 2 0 01-3.46 0" /></>);
export const Logout = I(<><path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4" /><polyline points="16 17 21 12 16 7" /> <line x1="21" y1="12" x2="9" y2="12" /></>);
export const ArrowLeft = I(<><line x1="19" y1="12" x2="5" y2="12" /><polyline points="12 19 5 12 12 5" /></>);
export const Crown = I(<path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l10-2.73z" />);
export const MapPin = I(<><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10 10-4.5 10-10S17.5 2 12 2z" /><circle cx="12" cy="10" r="2.5" /></>);
export const DollarSign = I(<><line x1="12" y1="1" x2="12" y2="23" /><path d="M17 5H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 000-7H17" /><path d="M12 5v14" /></>);
export const Coffee = I(<><path d="M10 2v2M14 2v2M5 8h14M5 8a2 2 0 012-2h10a2 2 0 012 2v10a2 2 0 01-2 2H7a2 2 0 01-2-2V8z" /><path d="M7 12h10" /><path d="M9 16h6" /></>);
export const FileText = I(<><path d="M14 2v4a2 2 0 01-2 2h-4a2 2 0 01-2-2V2" /><path d="M16 2v20a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h12" /><path d="M8 12h8" /><path d="M8 16h5" /></>);
export const Shield = I(<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />);
export const Trash2 = I(<><polyline points="3 6 5 6 21 6" /><path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2" /></>);
export const Edit = I(<><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z" /></>);
export const Plus = I(<><line x1="12" y1="5" x2="12" y2="19" /><line x1="5" y1="12" x2="19" y2="12" /></>);
export const Search = I(<><circle cx="11" cy="11" r="8" /><line x1="21" y1="21" x2="16.65" y2="16.65" /></>);
export const Filter = I(<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3" />);
export const ChevronDown = I(<polyline points="6 9 12 15 18 9" />);
export const ChevronUp = I(<polyline points="18 15 12 9 6 15" /></>);
export const Download = I(<><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></>);
export const Upload = I(<><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4" /><polyline points="17 8 12 3 7 8" /><line x1="12" y1="3" x2="12" y2="15" /></>);
export const Eye = I(<><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" /><circle cx="12" cy="12" r="3" /></>);
export const CheckCircle = I(<><path d="M22 11.08V12a10 10 0 11-5.93-9.14" /><polyline points="22 4 12 14.01 9 11.01" /></>);
export const XCircle = I(<><circle cx="12" cy="12" r="10" /><line x1="15" y1="9" x2="9" y2="15" /><line x1="9" y1="9" x2="15" y2="15" /></>);
export const ArrowUp = I(<><line x1="12" y1="19" x2="12" y2="5" /><polyline points="5 12 12 5 19 12" /></>);
export const ArrowDown = I(<><line x1="12" y1="5" x2="12" y2="19" /><polyline points="19 12 12 19 5 12" /></>);
export const Image = I(<><rect x="3" y="3" width="18" height="18" rx="2" /><circle cx="8.5" cy="8.5" r="1.5" /><polyline points="21 15 16 10 5 21" /></>);
export const Utensils = I(<><path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 002-2V2" /><path d="M7 2v20" /><path d="M21 15V2a5 5 0 00-5-5H6a5 5 0 00-5 5v13" /></>);
export const Tag = I(<><path d="M20.59 13.41l-7.17 7.17a2 2 0 01-2.83 0L2 12V2h10l8.59 8.59a2 2 0 010 2.82z" /><line x1="7" y1="7" x2="7.01" y2="7.01" /></>);

export const FACILITY_ICONS = {
  wifi: Wifi,
  colokan: Plug,
  ac: Snow,
  parkir: Car,
  mushola: Mosque,
  outdoor: Tree,
};
'''

with open(r'D:\UINAR\Fullstack\kopiku\frontend\app\components\Icons.js', 'w', encoding='utf-8') as f:
    f.write(clean_content)

print('Written successfully')
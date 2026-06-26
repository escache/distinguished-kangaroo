/*
 * OSINT-US Workflow Dashboard — tool catalogue
 * ---------------------------------------------
 * Inspired by the public "OSINT-US" start.me board, re-imagined as an
 * investigation WORKFLOW rather than a flat list of links.
 *
 * Each tool can deep-link directly into a search for the active target.
 * URL templates use tokens that the engine (app.js) resolves from the
 * current target value + detected type:
 *
 *   {q}      url-encoded full query           "john doe"  -> john%20doe
 *   {plus}   query with + between words        "john doe" -> john+doe
 *   {dash}   query lower-cased, dash-joined     "John Doe" -> john-doe
 *   {first}  first word (encoded)
 *   {last}   remaining words (encoded)
 *   {phone}  digits only                        "(415) 555" -> 415555
 *   {user}   username (strip leading @)
 *   {domain} bare host (strip scheme / path)
 *   {ip}     the value as-is (encoded)
 *   {email}  the value as-is (encoded)
 *   {url}    full url (for reverse-image / scanners), encoded
 *
 * A tool exposes a `links` map keyed by ENTITY TYPE. A tool only appears
 * for a target whose type it supports. `home` is an always-available
 * fallback link to the tool's landing page.
 */

const ENTITY_TYPES = [
  { id: "name", label: "Name", icon: "👤", hint: "First Last (US people search)" },
  { id: "username", label: "Username", icon: "🅰️", hint: "@handle / alias" },
  { id: "email", label: "Email", icon: "✉️", hint: "name@example.com" },
  { id: "phone", label: "Phone", icon: "📞", hint: "US phone number" },
  { id: "domain", label: "Domain", icon: "🌐", hint: "example.com" },
  { id: "ip", label: "IP address", icon: "📡", hint: "8.8.8.8" },
  { id: "address", label: "Address", icon: "🏠", hint: "Street, City, ST" },
  { id: "company", label: "Company", icon: "🏢", hint: "Business / org name" },
  { id: "image", label: "Image URL", icon: "🖼️", hint: "https://.../photo.jpg" },
  { id: "keyword", label: "Keyword", icon: "🔎", hint: "free-text search" },
];

const CATEGORIES = [
  { id: "engines", label: "Search engines", icon: "🔎" },
  { id: "people", label: "People search (US)", icon: "🧑‍🤝‍🧑" },
  { id: "phone", label: "Telephone", icon: "📞" },
  { id: "email", label: "Email", icon: "✉️" },
  { id: "username", label: "Usernames", icon: "🆔" },
  { id: "social", label: "SOCMINT / social", icon: "💬" },
  { id: "business", label: "Business records", icon: "🏢" },
  { id: "domain", label: "Domain / IP / web", icon: "🌐" },
  { id: "images", label: "Images & faces", icon: "🖼️" },
  { id: "maps", label: "Maps & geo", icon: "🗺️" },
];

const TOOLS = [
  /* ----------------------------- Search engines ----------------------------- */
  { name: "Google", cat: "engines", region: "global", home: "https://www.google.com",
    desc: "General web search; supports dorks.",
    links: { keyword: "https://www.google.com/search?q={q}", name: "https://www.google.com/search?q={q}",
      company: "https://www.google.com/search?q={q}", username: "https://www.google.com/search?q=%22{user}%22",
      email: "https://www.google.com/search?q=%22{email}%22", phone: "https://www.google.com/search?q=%22{q}%22",
      domain: "https://www.google.com/search?q=site:{domain}", address: "https://www.google.com/search?q={q}" } },
  { name: "DuckDuckGo", cat: "engines", region: "global", home: "https://duckduckgo.com",
    desc: "Privacy-focused search engine.",
    links: { keyword: "https://duckduckgo.com/?q={q}", name: "https://duckduckgo.com/?q={q}",
      company: "https://duckduckgo.com/?q={q}", username: "https://duckduckgo.com/?q=%22{user}%22",
      email: "https://duckduckgo.com/?q=%22{email}%22", phone: "https://duckduckgo.com/?q=%22{q}%22",
      address: "https://duckduckgo.com/?q={q}" } },
  { name: "Bing", cat: "engines", region: "global", home: "https://www.bing.com",
    desc: "Microsoft search; useful alternate index.",
    links: { keyword: "https://www.bing.com/search?q={q}", name: "https://www.bing.com/search?q={q}",
      company: "https://www.bing.com/search?q={q}", username: "https://www.bing.com/search?q=%22{user}%22",
      email: "https://www.bing.com/search?q=%22{email}%22", phone: "https://www.bing.com/search?q=%22{q}%22" } },
  { name: "Yandex", cat: "engines", region: "global", home: "https://yandex.com",
    desc: "Strong non-Western index; great for images.",
    links: { keyword: "https://yandex.com/search/?text={q}", name: "https://yandex.com/search/?text={q}",
      username: "https://yandex.com/search/?text=%22{user}%22", company: "https://yandex.com/search/?text={q}" } },

  /* ----------------------------- People search (US) ------------------------- */
  { name: "TruePeopleSearch", cat: "people", region: "US", home: "https://www.truepeoplesearch.com",
    desc: "Free US people search by name, phone or address.",
    links: { name: "https://www.truepeoplesearch.com/results?name={plus}",
      phone: "https://www.truepeoplesearch.com/results?phoneno={phone}",
      address: "https://www.truepeoplesearch.com/results?streetaddress={q}" } },
  { name: "FastPeopleSearch", cat: "people", region: "US", home: "https://www.fastpeoplesearch.com",
    desc: "Free US people lookup by name, phone, address.",
    links: { name: "https://www.fastpeoplesearch.com/name/{dash}",
      phone: "https://www.fastpeoplesearch.com/{phone}",
      address: "https://www.fastpeoplesearch.com/address/{dash}" } },
  { name: "ThatsThem", cat: "people", region: "US", home: "https://thatsthem.com",
    desc: "Reverse lookup across name, phone, email, address, IP.",
    links: { name: "https://thatsthem.com/name/{dash}", phone: "https://thatsthem.com/phone/{phone}",
      email: "https://thatsthem.com/email/{email}", ip: "https://thatsthem.com/ip-address/{ip}",
      address: "https://thatsthem.com/address/{dash}" } },
  { name: "Radaris", cat: "people", region: "US", home: "https://radaris.com",
    desc: "US public records & people profiles.",
    links: { name: "https://radaris.com/ng/search?ff={first}&fl={last}",
      phone: "https://radaris.com/p/phone/{phone}" } },
  { name: "Spokeo", cat: "people", region: "US", home: "https://www.spokeo.com",
    desc: "Aggregated people / contact data (paywalled detail).",
    links: { name: "https://www.spokeo.com/{dash}", phone: "https://www.spokeo.com/{phone}",
      email: "https://www.spokeo.com/email-search/{email}" } },
  { name: "Whitepages", cat: "people", region: "US", home: "https://www.whitepages.com",
    desc: "Contact, address and phone directory.",
    links: { name: "https://www.whitepages.com/name/{dash}", phone: "https://www.whitepages.com/phone/{phone}" } },
  { name: "Nuwber", cat: "people", region: "US", home: "https://nuwber.com",
    desc: "People & background records.",
    links: { name: "https://nuwber.com/search?name={plus}", phone: "https://nuwber.com/search?phone={phone}" } },
  { name: "Cubib", cat: "people", region: "US", home: "https://cubib.com",
    desc: "Free public-data / records search.",
    links: { name: "https://cubib.com/search.php?q={q}", company: "https://cubib.com/search.php?q={q}" } },
  { name: "WebMii", cat: "people", region: "global", home: "https://webmii.com",
    desc: "Name-based people search with web visibility score.",
    links: { name: "https://webmii.com/people?n=%22{q}%22" } },

  /* ----------------------------- Telephone ---------------------------------- */
  { name: "Truecaller", cat: "phone", region: "global", home: "https://www.truecaller.com",
    desc: "Caller-ID & spam database.",
    links: { phone: "https://www.truecaller.com/search/us/{phone}" } },
  { name: "Spy Dialer", cat: "phone", region: "US", home: "https://www.spydialer.com",
    desc: "Reverse phone & voicemail lookup.",
    links: { phone: "https://www.spydialer.com/default.aspx" } },
  { name: "Spytox", cat: "phone", region: "US", home: "https://www.spytox.com",
    desc: "Reverse phone / name / address lookup.",
    links: { phone: "https://www.spytox.com/reverse-phone-lookup/{phone}", name: "https://www.spytox.com/people/{dash}" } },
  { name: "Sync.me", cat: "phone", region: "global", home: "https://sync.me",
    desc: "Caller identification & reverse phone.",
    links: { phone: "https://sync.me/search/?number={phone}" } },
  { name: "USPhonebook", cat: "phone", region: "US", home: "https://www.usphonebook.com",
    desc: "Free reverse phone & people lookup.",
    links: { phone: "https://www.usphonebook.com/{phone}", name: "https://www.usphonebook.com/{dash}" } },

  /* ----------------------------- Email -------------------------------------- */
  { name: "Have I Been Pwned", cat: "email", region: "global", home: "https://haveibeenpwned.com",
    desc: "Check if an email appears in known breaches.",
    links: { email: "https://haveibeenpwned.com/account/{email}" } },
  { name: "Epieos", cat: "email", region: "global", home: "https://epieos.com",
    desc: "Reverse email lookup (Google/registered services).",
    links: { email: "https://epieos.com/?q={email}&t=email" } },
  { name: "Hunter.io", cat: "email", region: "global", home: "https://hunter.io",
    desc: "Find & verify email addresses for a domain.",
    links: { domain: "https://hunter.io/search/{domain}", email: "https://hunter.io/verify/{email}" } },
  { name: "EmailRep", cat: "email", region: "global", home: "https://emailrep.io",
    desc: "Reputation & exposure profile of an email.",
    links: { email: "https://emailrep.io/{email}" } },
  { name: "MX / Verify (Verifalia)", cat: "email", region: "global", home: "https://verifalia.com/validate-email",
    desc: "Validate deliverability of an email address.",
    links: { email: "https://verifalia.com/validate-email" } },

  /* ----------------------------- Usernames ---------------------------------- */
  { name: "WhatsMyName", cat: "username", region: "global", home: "https://whatsmyname.app",
    desc: "Enumerate a username across hundreds of sites.",
    links: { username: "https://whatsmyname.app/" } },
  { name: "Instant Username", cat: "username", region: "global", home: "https://instantusername.com",
    desc: "Live availability/presence check across services.",
    links: { username: "https://instantusername.com/#/{user}" } },
  { name: "Namechk", cat: "username", region: "global", home: "https://namechk.com",
    desc: "Username & domain availability across platforms.",
    links: { username: "https://namechk.com/" } },
  { name: "KnowEm", cat: "username", region: "global", home: "https://knowem.com",
    desc: "Brand / username presence across networks.",
    links: { username: "https://knowem.com/checkusernames.php?u={user}" } },
  { name: "Social Searcher", cat: "username", region: "global", home: "https://www.social-searcher.com",
    desc: "Real-time social media mention search.",
    links: { username: "https://www.social-searcher.com/social-buzz/?q5={user}", keyword: "https://www.social-searcher.com/social-buzz/?q5={q}" } },

  /* ----------------------------- SOCMINT / social --------------------------- */
  { name: "Facebook search", cat: "social", region: "global", home: "https://www.facebook.com",
    desc: "Search people / top results.",
    links: { name: "https://www.facebook.com/search/people/?q={q}", keyword: "https://www.facebook.com/search/top?q={q}",
      username: "https://www.facebook.com/{user}" } },
  { name: "X / Twitter search", cat: "social", region: "global", home: "https://twitter.com",
    desc: "Search posts & open a profile by handle.",
    links: { keyword: "https://twitter.com/search?q={q}&src=typed_query", name: "https://twitter.com/search?q={q}&src=typed_query",
      username: "https://twitter.com/{user}" } },
  { name: "Instagram", cat: "social", region: "global", home: "https://www.instagram.com",
    desc: "Open a profile by handle.",
    links: { username: "https://www.instagram.com/{user}/" } },
  { name: "LinkedIn", cat: "social", region: "global", home: "https://www.linkedin.com",
    desc: "Search people / companies.",
    links: { name: "https://www.linkedin.com/search/results/people/?keywords={q}",
      company: "https://www.linkedin.com/search/results/companies/?keywords={q}",
      keyword: "https://www.linkedin.com/search/results/all/?keywords={q}" } },
  { name: "TikTok", cat: "social", region: "global", home: "https://www.tiktok.com",
    desc: "Search content / open profile.",
    links: { keyword: "https://www.tiktok.com/search?q={q}", username: "https://www.tiktok.com/@{user}" } },
  { name: "Reddit", cat: "social", region: "global", home: "https://www.reddit.com",
    desc: "Search posts / open a user profile.",
    links: { keyword: "https://www.reddit.com/search/?q={q}", username: "https://www.reddit.com/user/{user}" } },
  { name: "YouTube", cat: "social", region: "global", home: "https://www.youtube.com",
    desc: "Search videos & channels.",
    links: { keyword: "https://www.youtube.com/results?search_query={q}", name: "https://www.youtube.com/results?search_query={q}",
      username: "https://www.youtube.com/results?search_query={user}" } },

  /* ----------------------------- Business records --------------------------- */
  { name: "OpenCorporates", cat: "business", region: "global", home: "https://opencorporates.com",
    desc: "Largest open database of companies worldwide.",
    links: { company: "https://opencorporates.com/companies?q={q}", name: "https://opencorporates.com/officers?q={q}" } },
  { name: "SEC EDGAR", cat: "business", region: "US", home: "https://www.sec.gov/edgar",
    desc: "US public-company filings & ownership.",
    links: { company: "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&company={plus}&type=&dateb=&owner=include&count=40" } },
  { name: "ProPublica Nonprofit", cat: "business", region: "US", home: "https://projects.propublica.org/nonprofits",
    desc: "US nonprofit (990) filings explorer.",
    links: { company: "https://projects.propublica.org/nonprofits/search?q={q}", name: "https://projects.propublica.org/nonprofits/search?q={q}" } },
  { name: "Dun & Bradstreet", cat: "business", region: "global", home: "https://www.dnb.com",
    desc: "Company profiles & business directory.",
    links: { company: "https://www.dnb.com/business-directory/company-search.html?term={q}" } },
  { name: "USA.gov state SOS", cat: "business", region: "US", home: "https://www.usa.gov/state-business",
    desc: "Directory of state Secretary-of-State registries.",
    links: { company: "https://www.google.com/search?q={q}+secretary+of+state+business+entity+search" } },

  /* ----------------------------- Domain / IP / web -------------------------- */
  { name: "urlscan.io", cat: "domain", region: "global", home: "https://urlscan.io",
    desc: "Scan & inspect a website's behaviour and assets.",
    links: { domain: "https://urlscan.io/domain/{domain}", ip: "https://urlscan.io/ip/{ip}" } },
  { name: "VirusTotal", cat: "domain", region: "global", home: "https://www.virustotal.com",
    desc: "Reputation for domains, IPs, URLs & files.",
    links: { domain: "https://www.virustotal.com/gui/domain/{domain}", ip: "https://www.virustotal.com/gui/ip-address/{ip}" } },
  { name: "Shodan", cat: "domain", region: "global", home: "https://www.shodan.io",
    desc: "Internet-connected host & service search.",
    links: { ip: "https://www.shodan.io/host/{ip}", domain: "https://www.shodan.io/search?query=hostname:{domain}", keyword: "https://www.shodan.io/search?query={q}" } },
  { name: "Censys", cat: "domain", region: "global", home: "https://search.censys.io",
    desc: "Host & certificate attack-surface search.",
    links: { ip: "https://search.censys.io/hosts/{ip}", domain: "https://search.censys.io/search?resource=hosts&q={domain}" } },
  { name: "crt.sh", cat: "domain", region: "global", home: "https://crt.sh",
    desc: "Certificate transparency logs (subdomain discovery).",
    links: { domain: "https://crt.sh/?q={domain}" } },
  { name: "who.is (WHOIS)", cat: "domain", region: "global", home: "https://who.is",
    desc: "Domain registration / WHOIS records.",
    links: { domain: "https://who.is/whois/{domain}" } },
  { name: "SecurityTrails", cat: "domain", region: "global", home: "https://securitytrails.com",
    desc: "Historical DNS, subdomains & WHOIS.",
    links: { domain: "https://securitytrails.com/domain/{domain}/dns" } },
  { name: "Wayback Machine", cat: "domain", region: "global", home: "https://web.archive.org",
    desc: "Historical snapshots of a site.",
    links: { domain: "https://web.archive.org/web/*/{domain}" } },
  { name: "BuiltWith", cat: "domain", region: "global", home: "https://builtwith.com",
    desc: "Technology stack profile of a website.",
    links: { domain: "https://builtwith.com/{domain}" } },
  { name: "IPinfo", cat: "domain", region: "global", home: "https://ipinfo.io",
    desc: "Geolocation, ASN & owner for an IP.",
    links: { ip: "https://ipinfo.io/{ip}" } },
  { name: "AbuseIPDB", cat: "domain", region: "global", home: "https://www.abuseipdb.com",
    desc: "Abuse / reputation reports for an IP.",
    links: { ip: "https://www.abuseipdb.com/check/{ip}" } },

  /* ----------------------------- Images & faces ----------------------------- */
  { name: "Google Images", cat: "images", region: "global", home: "https://images.google.com",
    desc: "Image search by keyword.",
    links: { keyword: "https://www.google.com/search?tbm=isch&q={q}", name: "https://www.google.com/search?tbm=isch&q={q}" } },
  { name: "Google Lens", cat: "images", region: "global", home: "https://lens.google.com",
    desc: "Reverse-image search by URL.",
    links: { image: "https://lens.google.com/uploadbyurl?url={url}" } },
  { name: "Yandex Images", cat: "images", region: "global", home: "https://yandex.com/images",
    desc: "Best reverse-image engine for faces/places.",
    links: { image: "https://yandex.com/images/search?rpt=imageview&url={url}", keyword: "https://yandex.com/images/search?text={q}" } },
  { name: "Bing Visual", cat: "images", region: "global", home: "https://www.bing.com/visualsearch",
    desc: "Reverse image & keyword image search.",
    links: { image: "https://www.bing.com/images/search?q=imgurl:{url}&view=detailv2&iss=sbi", keyword: "https://www.bing.com/images/search?q={q}" } },
  { name: "TinEye", cat: "images", region: "global", home: "https://tineye.com",
    desc: "Find where an image appears online.",
    links: { image: "https://tineye.com/search?url={url}" } },
  { name: "PimEyes", cat: "images", region: "global", home: "https://pimeyes.com",
    desc: "Face search engine (upload an image).",
    links: { image: "https://pimeyes.com/en" } },

  /* ----------------------------- Maps & geo --------------------------------- */
  { name: "Google Maps", cat: "maps", region: "global", home: "https://www.google.com/maps",
    desc: "Map, satellite & street-view of an address.",
    links: { address: "https://www.google.com/maps/search/{q}", company: "https://www.google.com/maps/search/{q}" } },
  { name: "Bing Maps", cat: "maps", region: "global", home: "https://www.bing.com/maps",
    desc: "Alternate maps & bird's-eye imagery.",
    links: { address: "https://www.bing.com/maps?q={q}" } },
  { name: "OpenStreetMap", cat: "maps", region: "global", home: "https://www.openstreetmap.org",
    desc: "Open map data & search.",
    links: { address: "https://www.openstreetmap.org/search?query={q}" } },
];

/* Suggested investigation workflow (the "easy workflow" guidance). */
const WORKFLOW_STEPS = [
  { id: 1, title: "Define & validate", text: "Confirm the identifier type (name, email, phone, username, domain…). Normalise it before pivoting." },
  { id: 2, title: "Search engines", text: "Run broad engine searches with quotes & dorks to surface low-hanging results." },
  { id: 3, title: "Resolve the person/entity", text: "Use people-search, business-records or WHOIS tools to attach real-world identity." },
  { id: 4, title: "Enumerate accounts", text: "Pivot identifiers into usernames, emails and phones; check breaches & account presence." },
  { id: 5, title: "Social footprint", text: "Map social media profiles & activity (SOCMINT)." },
  { id: 6, title: "Media & geo", text: "Reverse-image faces/photos and geolocate addresses." },
  { id: 7, title: "Record & report", text: "Mark each tool reviewed, take notes, and export a clean report." },
];

// expose
window.OSINT = { ENTITY_TYPES, CATEGORIES, TOOLS, WORKFLOW_STEPS };

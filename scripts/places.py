"""Countries and cities, for boards that name the place loosely. Not a command: import it.

`country(name)` gives one spelling per country. `guess(location)` finds the
country behind a city or a free-text location. `outside(name, extra)` says
whether a posting falls outside the search area: Europe, plus whatever
`extra_countries` in config/search.json adds.
"""
import re
import unicodedata

EUROPE = set("""Albania, Andorra, Austria, Belgium, Bosnia and Herzegovina, Bulgaria, Croatia, Cyprus, Czechia, Denmark,
Estonia, Finland, France, Germany, Greece, Hungary, Iceland, Ireland, Italy, Kosovo, Latvia, Liechtenstein, Lithuania,
Luxembourg, Malta, Moldova, Monaco, Montenegro, Netherlands, North Macedonia, Norway, Poland, Portugal, Romania,
San Marino, Serbia, Slovakia, Slovenia, Spain, Sweden, Switzerland, Ukraine, United Kingdom""".replace("\n", " ").split(", "))

ALIASES = {
    "the netherlands": "Netherlands", "nederland": "Netherlands", "holland": "Netherlands", "uk": "United Kingdom",
    "great britain": "United Kingdom", "england": "United Kingdom", "scotland": "United Kingdom", "wales": "United Kingdom",
    "northern ireland": "United Kingdom", "deutschland": "Germany", "osterreich": "Austria", "schweiz": "Switzerland",
    "suisse": "Switzerland", "svizzera": "Switzerland", "czech republic": "Czechia", "sverige": "Sweden", "norge": "Norway",
    "danmark": "Denmark", "suomi": "Finland", "espana": "Spain", "italia": "Italy", "belgique": "Belgium", "belgie": "Belgium",
    "slovak republic": "Slovakia", "republic of moldova": "Moldova", "macedonia": "North Macedonia", "turkey": "Türkiye",
    "turkiye": "Türkiye", "usa": "United States", "united states of america": "United States", "republic of ireland": "Ireland",
    "uae": "United Arab Emirates", "republic of korea": "South Korea", "korea": "South Korea", "european union": "Europe",
}

# University cities by country. Only used on location fields, never on running text.
_CITIES = """
Italy: milan milano rome roma florence firenze bologna turin torino trento pisa padua padova naples napoli venice venezia genoa genova trieste pavia siena verona palermo catania bari parma modena lucca bolzano ferrara perugia salerno udine brescia bergamo
France: paris lyon grenoble toulouse nice marseille bordeaux rennes nantes strasbourg lille montpellier palaiseau saclay gif-sur-yvette villeneuve-d'ascq le-chesnay nancy dijon caen rouen besancon brest orleans tours clermont-ferrand compiegne sophia-antipolis valbonne villeurbanne talence cachan evry montbonnot le-mans poitiers reims
Germany: berlin munich munchen garching freising hamburg heidelberg tubingen tuebingen stuttgart saarbrucken leipzig dresden bonn cologne koln aachen frankfurt darmstadt mannheim gottingen freiburg konstanz constance potsdam jena kiel bremen bremerhaven hannover hanover karlsruhe heilbronn mainz marburg giessen wurzburg erlangen nuremberg nurnberg regensburg bayreuth bamberg passau augsburg bielefeld munster dortmund bochum duisburg essen dusseldorf siegen kassel halle magdeburg rostock greifswald chemnitz freiberg weimar ilmenau erfurt oldenburg osnabruck paderborn wuppertal kaiserslautern trier koblenz ulm hohenheim julich braunschweig lubeck cottbus hagen mulheim
Austria: vienna wien graz innsbruck linz salzburg klagenfurt leoben klosterneuburg krems
Switzerland: zurich geneva geneve lausanne basel bern berne fribourg neuchatel lugano gallen lucerne luzern villigen dubendorf winterthur davos
Netherlands: amsterdam rotterdam utrecht delft eindhoven leiden groningen nijmegen maastricht tilburg enschede wageningen hague
Belgium: brussels brussel bruxelles elsene ixelles jette leuven ghent gent zwijnaarde antwerp antwerpen liege namur mons hasselt louvain-la-neuve
Sweden: stockholm solna uppsala lund malmo gothenburg goteborg linkoping umea orebro karlstad halmstad lulea vaxjo jonkoping skovde sundsvall ostersund gavle boras visby alnarp
Norway: oslo bergen trondheim tromso stavanger kristiansand as gjovik alesund bodo narvik halden
Denmark: copenhagen kobenhavn aarhus odense aalborg lyngby roskilde frederiksberg esbjerg
Finland: helsinki espoo tampere turku oulu jyvaskyla kuopio joensuu lappeenranta vaasa rovaniemi
Ireland: dublin cork galway limerick maynooth athlone
Spain: madrid barcelona valencia seville sevilla granada bilbao zaragoza salamanca malaga pamplona santander tarragona girona bellaterra leioa alicante murcia vigo santiago-de-compostela san-sebastian donostia
Portugal: lisbon lisboa porto coimbra braga aveiro evora covilha faro
Poland: warsaw warszawa krakow cracow wroclaw gdansk poznan lodz lublin katowice gliwice torun szczecin
Czechia: prague praha brno olomouc ostrava plzen liberec
Hungary: budapest szeged debrecen pecs
Greece: athens thessaloniki heraklion patras ioannina
Cyprus: nicosia limassol
Slovenia: ljubljana maribor koper
Croatia: zagreb split rijeka osijek zadar
Serbia: belgrade beograd nis
Romania: bucharest cluj cluj-napoca timisoara iasi brasov
Bulgaria: sofia plovdiv varna
Slovakia: bratislava kosice zilina
Estonia: tallinn tartu
Latvia: riga
Lithuania: vilnius kaunas
Luxembourg: esch-sur-alzette belval
Iceland: reykjavik akureyri
Malta: msida valletta
China: beijing shanghai suzhou ningbo shenzhen hong-kong guangzhou hangzhou
Singapore: singapore
Japan: tokyo kyoto osaka okinawa sapporo sendai nagoya fukuoka
Australia: sydney melbourne brisbane perth adelaide canberra
United States: boston new-york chicago seattle houston pittsburgh
Canada: toronto montreal vancouver waterloo ottawa calgary
United Arab Emirates: dubai abu-dhabi
Qatar: doha
"""


def fold(s):
    """Lower case, no accents: 'Zürich' and 'zurich' are the same place."""
    s = (s or "").lower().replace("ß", "ss").replace("ø", "o").replace("æ", "ae").replace("ł", "l").replace("đ", "d")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


_BY_NAME = {fold(c): c for c in EUROPE}
CITIES = {}
for _line in _CITIES.strip().splitlines():
    _country, _, _names = _line.partition(": ")
    _BY_NAME.setdefault(fold(_country), _country)
    for _name in _names.split():
        CITIES[_name.replace("-", " ")] = _country


def country(name):
    """One spelling per country; an unknown name comes back trimmed, unchanged."""
    key = re.sub(r"\s+", " ", fold(name)).strip(" .")
    return ALIASES.get(key) or _BY_NAME.get(key) or (name or "").strip()


def guess(location, default=""):
    """The country a location names, directly or through a university city."""
    flat = " " + re.sub(r"[^a-z']+", " ", fold(location)).strip() + " "
    names = {**_BY_NAME, **ALIASES}
    for name in sorted(names, key=len, reverse=True):
        if f" {name} " in flat:
            return country(name)
    found = [(flat.index(f" {c} "), where) for c, where in CITIES.items() if f" {c} " in flat]
    return min(found)[1] if found else default


def outside(name, extra=()):
    """True when a posting lies outside Europe and outside the extra countries. Unknown is not outside."""
    where = country(name)
    return bool(where) and where != "Europe" and where not in EUROPE and where not in {country(e) for e in extra or ()}

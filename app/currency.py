"""Expected geographic currencies, not verified currencies of Kaggle prices."""
_GROUPS = {
    'USD': 'Asheville|Austin|Boston|Bozeman|Broward County|Chicago|Clark County, NV|Columbus|Dallas|Denver|Fort Worth|Hawaii|Jersey City|Los Angeles|Nashville|New Orleans|New York City|Newark|Oakland|Pacific Grove|Portland|Rhode Island|Rochester|Salem, OR|San Diego|San Francisco|San Mateo County|Santa Clara County|Santa Cruz County|Seattle|Twin Cities MSA|Washington, D.C',
    'EUR': 'Amsterdam|Antwerp|Athens|Barcelona|Bergamo|Berlin|Bologna|Bordeaux|Brussels|Crete|Dublin|Euskadi|Florence|Ghent|Girona|Ireland|Lisbon|Lyon|Madrid|Mallorca|Malta|Menorca|Milan|Munich|Naples|Paris|Porto|Puglia|Riga|Rotterdam|Sicily|South Aegean|The Hague|Thessaloniki|Valencia|Venice|Vienna',
    'GBP': 'Bristol|Edinburgh|Greater Manchester|London',
    'AUD': 'Barossa Valley|Barwon South West, Vic|Brisbane|Melbourne|Mid North Coast|Mornington Peninsula|Northern Rivers|Sunshine Coast|Sydney|Tasmania|Western Australia',
    'CAD': 'Montreal|New Brunswick|Ottawa|Quebec City|Toronto|Vancouver|Winnipeg',
    'THB': 'Bangkok', 'ZAR': 'Cape Town', 'DKK': 'Copenhagen', 'CHF': 'Geneva|Vaud',
    'HKD': 'Hong Kong', 'TRY': 'Istanbul', 'MXN': 'Mexico City', 'NOK': 'Oslo',
    'CZK': 'Prague', 'BRL': 'Rio de Janeiro', 'SGD': 'Singapore', 'TWD': 'Taipei', 'BZD': 'Belize',
}
_CURRENCIES = {city.casefold(): code for code, cities in _GROUPS.items() for city in cities.split('|')}


def inferred_currency(city):
    # Ambiguous place names (e.g. Cambridge, Albany, Victoria) remain unknown.
    return _CURRENCIES.get(city.strip().casefold()) if isinstance(city, str) else None

ELEMENTS = [
("H","Hydrogen",1,1),("He","Helium",1,18),
("Li","Lithium",2,1),("Be","Beryllium",2,2),("B","Boron",2,13),("C","Carbon",2,14),("N","Nitrogen",2,15),("O","Oxygen",2,16),("F","Fluorine",2,17),("Ne","Neon",2,18),
("Na","Sodium",3,1),("Mg","Magnesium",3,2),("Al","Aluminium",3,13),("Si","Silicon",3,14),("P","Phosphorus",3,15),("S","Sulfur",3,16),("Cl","Chlorine",3,17),("Ar","Argon",3,18),
("K","Potassium",4,1),("Ca","Calcium",4,2),("Sc","Scandium",4,3),("Ti","Titanium",4,4),("V","Vanadium",4,5),("Cr","Chromium",4,6),("Mn","Manganese",4,7),("Fe","Iron",4,8),("Co","Cobalt",4,9),("Ni","Nickel",4,10),("Cu","Copper",4,11),("Zn","Zinc",4,12),("Ga","Gallium",4,13),("Ge","Germanium",4,14),("As","Arsenic",4,15),("Se","Selenium",4,16),("Br","Bromine",4,17),("Kr","Krypton",4,18),
("Rb","Rubidium",5,1),("Sr","Strontium",5,2),("Y","Yttrium",5,3),("Zr","Zirconium",5,4),("Nb","Niobium",5,5),("Mo","Molybdenum",5,6),("Tc","Technetium",5,7),("Ru","Ruthenium",5,8),("Rh","Rhodium",5,9),("Pd","Palladium",5,10),("Ag","Silver",5,11),("Cd","Cadmium",5,12),("In","Indium",5,13),("Sn","Tin",5,14),("Sb","Antimony",5,15),("Te","Tellurium",5,16),("I","Iodine",5,17),("Xe","Xenon",5,18),
("Cs","Caesium",6,1),("Ba","Barium",6,2),("La","Lanthanum",6,3),("Hf","Hafnium",6,4),("Ta","Tantalum",6,5),("W","Tungsten",6,6),("Re","Rhenium",6,7),("Os","Osmium",6,8),("Ir","Iridium",6,9),("Pt","Platinum",6,10),("Au","Gold",6,11),("Hg","Mercury",6,12),("Tl","Thallium",6,13),("Pb","Lead",6,14),("Bi","Bismuth",6,15),("Po","Polonium",6,16),("At","Astatine",6,17),("Rn","Radon",6,18),
("Fr","Francium",7,1),("Ra","Radium",7,2),("Ac","Actinium",7,3),("Rf","Rutherfordium",7,4),("Db","Dubnium",7,5),("Sg","Seaborgium",7,6),("Bh","Bohrium",7,7),("Hs","Hassium",7,8),("Mt","Meitnerium",7,9),("Ds","Darmstadtium",7,10),("Rg","Roentgenium",7,11),("Cn","Copernicium",7,12),("Nh","Nihonium",7,13),("Fl","Flerovium",7,14),("Mc","Moscovium",7,15),("Lv","Livermorium",7,16),("Ts","Tennessine",7,17),("Og","Oganesson",7,18)]
LANTHANIDES = ["Ce","Pr","Nd","Pm","Sm","Eu","Gd","Tb","Dy","Ho","Er","Tm","Yb","Lu"]
ACTINIDES = ["Th","Pa","U","Np","Pu","Am","Cm","Bk","Cf","Es","Fm","Md","No","Lr"]
ATOMIC_SYMBOLS = [
    "H","He","Li","Be","B","C","N","O","F","Ne",
    "Na","Mg","Al","Si","P","S","Cl","Ar",
    "K","Ca","Sc","Ti","V","Cr","Mn","Fe","Co","Ni","Cu","Zn","Ga","Ge","As","Se","Br","Kr",
    "Rb","Sr","Y","Zr","Nb","Mo","Tc","Ru","Rh","Pd","Ag","Cd","In","Sn","Sb","Te","I","Xe",
    "Cs","Ba","La","Ce","Pr","Nd","Pm","Sm","Eu","Gd","Tb","Dy","Ho","Er","Tm","Yb","Lu",
    "Hf","Ta","W","Re","Os","Ir","Pt","Au","Hg","Tl","Pb","Bi","Po","At","Rn",
    "Fr","Ra","Ac","Th","Pa","U","Np","Pu","Am","Cm","Bk","Cf","Es","Fm","Md","No","Lr",
    "Rf","Db","Sg","Bh","Hs","Mt","Ds","Rg","Cn","Nh","Fl","Mc","Lv","Ts","Og",
]
ORDER = ATOMIC_SYMBOLS
ATOMIC_NUMBERS = {symbol: number for number, symbol in enumerate(ATOMIC_SYMBOLS, start=1)}


# Broad periodic-table families used only for visual grouping in the UI.
_ALKALI = {"Li", "Na", "K", "Rb", "Cs", "Fr"}
_ALKALINE = {"Be", "Mg", "Ca", "Sr", "Ba", "Ra"}
_NOBLE = {"He", "Ne", "Ar", "Kr", "Xe", "Rn", "Og"}
_HALOGENS = {"F", "Cl", "Br", "I", "At", "Ts"}
_NONMETALS = {"H", "C", "N", "O", "P", "S", "Se"}
_METALLOIDS = {"B", "Si", "Ge", "As", "Sb", "Te", "Po"}
_POST_TRANSITION = {"Al", "Ga", "In", "Sn", "Tl", "Pb", "Bi", "Nh", "Fl", "Mc", "Lv"}
_LANTHANIDE_SET = set(LANTHANIDES) | {"La"}
_ACTINIDE_SET = set(ACTINIDES) | {"Ac"}

def element_category(symbol):
    if symbol in _ALKALI: return "alkali"
    if symbol in _ALKALINE: return "alkaline"
    if symbol in _NOBLE: return "noble"
    if symbol in _HALOGENS: return "halogen"
    if symbol in _NONMETALS: return "nonmetal"
    if symbol in _METALLOIDS: return "metalloid"
    if symbol in _POST_TRANSITION: return "post-transition"
    if symbol in _LANTHANIDE_SET: return "lanthanide"
    if symbol in _ACTINIDE_SET: return "actinide"
    return "transition"


# Names for the detached f-block rows, used by the periodic-table UI.
LANTHANIDE_NAMES = {
    "Ce": "Cerium", "Pr": "Praseodymium", "Nd": "Neodymium",
    "Pm": "Promethium", "Sm": "Samarium", "Eu": "Europium",
    "Gd": "Gadolinium", "Tb": "Terbium", "Dy": "Dysprosium",
    "Ho": "Holmium", "Er": "Erbium", "Tm": "Thulium",
    "Yb": "Ytterbium", "Lu": "Lutetium",
}
ACTINIDE_NAMES = {
    "Th": "Thorium", "Pa": "Protactinium", "U": "Uranium",
    "Np": "Neptunium", "Pu": "Plutonium", "Am": "Americium",
    "Cm": "Curium", "Bk": "Berkelium", "Cf": "Californium",
    "Es": "Einsteinium", "Fm": "Fermium", "Md": "Mendelevium",
    "No": "Nobelium", "Lr": "Lawrencium",
}

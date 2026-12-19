import re, json

# ============ 1) GLOSARIO (inglés en minúsculas y sin guiones -> español de Colombia) ============
GLOSARIO = {
 # comodines
 "sidesalad": "una ensalada de acompañamiento", "greensalad": "una ensalada verde", "1 cup": "1 taza de",
 "green salad": "ensalada verde", "breakfast burrito": "burrito de desayuno", "breakfast bowl": "bowl de desayuno",
 # panes, cereales y pastas
 "whole grain bread": "pan integral", "whole grain toast": "tostada integral",
 "whole grain buns": "panes integrales", "whole grain bun": "pan integral",
 "whole grain tortilla": "tortilla integral", "whole grain pasta": "pasta integral",
 "whole grain pita": "pan pita integral", "whole grain crackers": "galletas saladas integrales",
 "avocado toast": "tostada de aguacate", "vegan toast": "tostada vegana",
 "naan bread": "pan naan", "cornbread": "pan de maíz", "bread": "pan", "toast": "tostada",
 "crackers": "galletas saladas", "buns": "panes", "bun": "pan", "tortilla": "tortilla",
 "brown rice noodles": "fideos de arroz integral", "rice noodles": "fideos de arroz",
 "brown rice": "arroz integral", "rice cakes": "galletas de arroz", "rice": "arroz", "noodles": "fideos",
 "quinoa": "quinua", "oatmeal": "avena", "overnight oats": "avena remojada", "granola": "granola",
 "popcorn": "palomitas de maíz", "pancakes": "panqueques", "syrup": "sirope", "pasta": "pasta",
 "spaghetti squash": "calabaza espagueti", "spaghetti": "espagueti",
 # proteínas
 "chicken breast": "pechuga de pollo", "grilled chicken breast": "pechuga de pollo a la parrilla",
 "grilled chicken": "pollo a la parrilla", "grilled steak": "bistec a la parrilla",
 "grilled salmon": "salmón a la parrilla", "grilled vegetables": "verduras a la parrilla",
 "grilled tofu": "tofu a la parrilla", "baked chicken": "pollo al horno", "baked fish": "pescado al horno",
 "baked salmon": "salmón al horno", "baked potato": "papa al horno",
 "chicken caesar salad": "ensalada César con pollo", "chicken salad": "ensalada de pollo",
 "tuna salad": "ensalada de atún", "turkey breast": "pechuga de pavo", "smoked salmon": "salmón ahumado",
 "scrambled eggs": "huevos revueltos", "scrambled tofu": "tofu revuelto", "roast beef": "rosbif",
 "beef": "carne de res", "steak": "bistec", "chicken": "pollo", "turkey": "pavo", "salmon": "salmón",
 "tuna": "atún", "fish": "pescado", "eggs": "huevos", "egg": "huevo", "bacon": "tocineta",
 "tofu": "tofu", "tempeh": "tempeh", "protein powder": "proteína en polvo", "protein": "proteína",
 # legumbres
 "black beans": "frijoles negros", "black bean": "frijoles negros", "beans": "frijoles", "bean": "frijoles",
 "chickpeas": "garbanzos", "chickpea": "garbanzos", "lentils": "lentejas", "lentil": "lentejas",
 "hummus": "hummus", "green beans": "habichuelas", "peas": "arvejas",
 # verduras y frutas
 "mixed greens": "hojas verdes mixtas", "greens": "hojas verdes",
 "roasted sweet potatoes": "batatas asadas", "roasted sweet potato": "batata asada",
 "roasted chickpeas": "garbanzos tostados", "roasted vegetables": "verduras asadas",
 "steamed vegetables": "verduras al vapor", "steamed broccoli": "brócoli al vapor",
 "raw vegetables": "verduras crudas", "mashed potatoes": "puré de papa",
 "sweet potatoes": "batatas", "sweet potato": "batata", "potato": "papa",
 "vegetables": "verduras", "vegetable": "verduras", "veggies": "verduras", "veggie": "verduras",
 "broccoli": "brócoli", "spinach": "espinaca", "asparagus": "espárragos", "avocado": "aguacate",
 "mushrooms": "champiñones", "tomato": "tomate", "carrots": "zanahorias", "carrot": "zanahoria",
 "celery": "apio", "cucumber": "pepino", "salad": "ensalada", "salsa": "salsa",
 "fruit salad": "ensalada de frutas", "dried cranberries": "arándanos deshidratados",
 "dried fruits": "frutas deshidratadas", "dried fruit": "fruta deshidratada",
 "berries": "frutos rojos", "banana": "banano", "apple": "manzana", "fruit": "fruta",
 # frutos secos, semillas, lácteos
 "mixed nuts": "frutos secos mixtos", "nuts": "frutos secos", "nut": "frutos secos",
 "chia seeds": "semillas de chía", "flax seeds": "semillas de linaza", "seeds": "semillas",
 "almonds": "almendras", "almond": "almendras", "peanut": "maní", "cashew": "anacardos",
 "almond butter": "mantequilla de almendras", "peanut butter": "mantequilla de maní",
 "nut butter": "mantequilla de frutos secos", "almond milk": "leche de almendras",
 "plant based milk": "bebida vegetal", "milk": "leche", "coconut yogurt": "yogur de coco",
 "greek yogurt": "yogur griego", "yogurt": "yogur", "cottage cheese": "queso cottage",
 "string cheese": "queso en hebras", "parmesan cheese": "queso parmesano", "vegan cheese": "queso vegano",
 "cashew cheese": "queso de anacardos", "cashew cream sauce": "salsa cremosa de anacardos", "cheese": "queso",
 "dark chocolate": "chocolate oscuro", "nutritional yeast": "levadura nutricional",
 "olive oil": "aceite de oliva", "cinnamon": "canela",
 "energy bar": "barra energética", "protein bar": "barra de proteína",
 "trail mix": "mezcla tipo trail mix",
 # salsas y aderezos
 "marinara sauce": "salsa marinara", "tomato sauce": "salsa de tomate",
 "vegetable sauce": "salsa de verduras", "pesto sauce": "salsa pesto", "tahini dressing": "aderezo de tahini",
 "tahini": "tahini", "marinara": "marinara", "sauce": "salsa",
 # platos sueltos y combinaciones fijas
 "smoothie": "batido", "chili": "chili", "lasagna": "lasaña", "burgers": "hamburguesas",
 "burger": "hamburguesa", "burrito": "burrito", "wrap": "wrap", "soup": "sopa", "stew": "estofado",
 "curry": "curry", "fajitas": "fajitas", "skewers": "brochetas", "burrito bowl": "bowl estilo burrito",
 "hummus and veggie sticks": "hummus con palitos de verduras",
 "hummus and vegetable sticks": "hummus con palitos de verduras", "hummus and veggies": "hummus con verduras",
}

# ============ 2) PLATOS "CABEZA": "X de <ingredientes>" (nombre en español, género) ============
CABEZAS = {
 "stir fry": ("salteado", "m"), "curry": ("curry", "m"), "stew": ("estofado", "m"), "soup": ("sopa", "f"),
 "burgers": ("hamburguesas", "fp"), "burger": ("hamburguesa", "f"),
 "breakfast burrito": ("burrito de desayuno", "m"), "burrito bowl": ("bowl estilo burrito", "m"),
 "burrito": ("burrito", "m"),
 "breakfast bowl": ("bowl de desayuno", "m"), "bowl": ("bowl", "m"),
 "wraps": ("wraps", "mp"), "wrap": ("wrap", "m"), "scramble": ("revuelto", "m"),
 "salad": ("ensalada", "f"), "pasta bake": ("pasta al horno", "f"), "pasta": ("pasta", "f"),
 "sandwich": ("sándwich", "m"), "lasagna": ("lasaña", "f"), "chili": ("chili", "m"), "loaf": ("pastel", "m"),
 "omelet": ("omelette", "m"), "porridge": ("gachas", "fp"), "parfait": ("parfait", "m"),
 "pancakes": ("panqueques", "mp"), "smoothie": ("batido", "m"), "shake": ("batido", "m"),
 "fajitas": ("fajitas", "fp"), "skewers": ("brochetas", "fp"), "meatballs": ("albóndigas", "fp"),
 "frittata": ("frittata", "f"), "pizza": ("pizza", "f"), "mix": ("mezcla", "f"),
 "sticks": ("palitos", "mp"), "slices": ("rodajas", "fp"), "fries": ("papas fritas", "fp"),
 "butter": ("mantequilla", "f"), "milk": ("leche", "f"), "sauce": ("salsa", "f"), "dressing": ("aderezo", "m"),
}
HEAD_RE = re.compile(r"^(?P<mods>.+?) (?P<head>" + "|".join(
    re.escape(h) for h in sorted(CABEZAS, key=len, reverse=True)) + r")$")

# adjetivos que van después del plato: masc., fem., masc. plural, fem. plural
ADJ = {"vegan": ("vegano", "vegana", "veganos", "veganas"),
       "vegetarian": ("vegetariano", "vegetariana", "vegetarianos", "vegetarianas"),
       "low fat": ("bajo en grasa", "baja en grasa", "bajos en grasa", "bajas en grasa")}


def _normalizar(t):
    s = t.strip().lower().replace("-", " ")
    s = re.sub(r"\s+", " ", s)
    s = s.replace("wholegrain", "whole grain").replace("whole wheat", "whole grain")
    s = s.replace("a side salad", "sidesalad").replace("a green salad", "greensalad")
    return s


def _unir(partes):
    if len(partes) == 1:
        return partes[0]
    ultimo = partes[-1]
    y = " e " if re.match(r"^(i|hi(?!e))", ultimo.lower()) else " y "
    return ", ".join(partes[:-1]) + y + ultimo


def _forma(base, adj):
    w = base.split()[0].lower()
    plural = w.endswith("s")
    fem = w.endswith("a") or w.endswith("as")
    return ADJ[adj][(2 if plural else 0) + (1 if fem else 0)]


def _escanear(seg):
    # reemplazo palabra por palabra con la frase más larga del glosario (sin re-reemplazar)
    tokens, out, i = seg.split(), [], 0
    while i < len(tokens):
        for n in range(min(4, len(tokens) - i), 0, -1):
            frase = " ".join(tokens[i:i + n])
            if frase in GLOSARIO:
                out.append(GLOSARIO[frase]); i += n; break
        else:
            out.append(tokens[i]); i += 1
    return " ".join(out)


def _seg(seg, lista=False):
    seg = seg.strip()
    if seg in GLOSARIO:
        return GLOSARIO[seg]
    if lista and " and " in seg:
        return _unir([_seg(p, True) for p in seg.split(" and ")])
    for pref, es in (("a side of ", "una porción de "), ("a sprinkle of ", "un toque de "),
                     ("a touch of ", "un toque de "), ("a ", "")):
        if seg.startswith(pref):
            return es + _seg(seg[len(pref):], lista)
    m = HEAD_RE.match(seg)
    if m:
        mods, cab = m.group("mods"), m.group("head")
        adj = None
        for a in ADJ:
            if mods == a or mods.startswith(a + " "):
                adj, mods = a, mods[len(a):].strip(); break
        es_cab = CABEZAS[cab][0]
        base = es_cab + (" de " + _unir([_seg(p) for p in mods.split(" and ")]) if mods else "")
        return base + (" " + _forma(es_cab, adj) if adj else "")
    if " and " in seg:
        return _unir([_seg(p) for p in seg.split(" and ")])
    for a in ADJ:
        if seg.startswith(a + " "):
            base = _seg(seg[len(a) + 1:])
            return base + " " + _forma(base, a)
    return _escanear(seg)


def traducir(texto):
    s = _normalizar(texto)
    partes = re.split(r" (with|on) ", s)
    out = _seg(partes[0])
    for i in range(1, len(partes), 2):
        out += (" con " if partes[i] == "with" else " en ") + _seg(partes[i + 1], True)
    return out[:1].upper() + out[1:]


# ============ 3) EJECUCIÓN EN COLAB (usa el DataFrame df) ============
if "df" in globals():
    cols = ["breakfast_suggestion", "lunch_suggestion", "dinner_suggestion", "snack_suggestion"]
    unicos = sorted(set(df[cols].values.ravel()))
    tabla = {t: traducir(t) for t in unicos}

    # palabras que quedaron sin traducir (están en los textos originales y siguen en el resultado)
    vocab_en = set(re.findall(r"[a-z]+", " ".join(unicos).lower()))
    validas = {"tofu", "tempeh", "hummus", "chili", "curry", "burrito", "wrap", "wraps", "pizza", "salsa",
               "bowl", "parfait", "granola", "omelette", "frittata", "fajitas", "pasta", "a", "tahini",
               "marinara", "pesto", "cottage", "chocolate", "naan", "pita", "tortilla", "trail", "mix"}
    pendientes = sorted({w for t in tabla.values() for w in re.findall(r"[a-záéíóúñ]+", t.lower())
                         if w in vocab_en and w not in validas})
    print("Textos únicos:", len(tabla))
    print("Palabras sin traducir:", pendientes if pendientes else "ninguna")
    print()
    for en in unicos[::12]:                       # una de cada 12 para revisar
        print(en, "\n  →", tabla[en])

    with open("traducciones_menu.json", "w", encoding="utf-8") as f:
        json.dump(tabla, f, ensure_ascii=False, indent=1)
    print("\nArchivo guardado: traducciones_menu.json")

/* ==========================================================================
   CubeShelf — Baby Food Cube & Freezer Inventory Tracker (US / UK edition)
   Site settings · edit this file only; changes apply on the next load (no build).

   1) Site URL — siteUrl
   2) Freezer storage limit — shelfLife
      Frozen homemade baby food follows the FoodSafety.gov guideline:
      1–2 days in the fridge, 1–2 months in the freezer.
        - mo1 (default): 30 days (1 month · best quality)
        - mo2:           60 days (2 months · FoodSafety.gov)
        - d14:           14 days (short storage)
      red / amber are the D-day traffic-light thresholds (days left) for each mode.
      Legacy values stored by v1 (std7 / home14) migrate automatically in app.js.
   3) Cube size units — units
      oz (default; 1 oz ≈ 30 g), tbsp (1 tbsp ≈ 15 g), g.
   4) FDA Top 9 allergens — allergens (tracker rows in the Allergy tab)
   5) Texture / stage tags — textures (Purée · Mashed · Finger food (BLW))
   6) Overseas affiliate slot — affiliate
      - No affiliate link yet, so enabled: false / url: ''.
      - While off, the card shows only neutral freezer-prep tips (no link, no ad).
   7) Printable labels PDF slot — guide
      - The in-app Print labels button works offline. When a PDF product exists,
        put its URL in url and set enabled: true to show the extra link.
   ========================================================================== */

window.CUBESHELF_CONFIG = {
  siteName: 'CubeShelf',
  siteTagline: 'Baby Food Cube & Freezer Inventory Tracker',
  siteUrl: 'https://koreansumilim.github.io/baby-food-cube-tracker-en/',
  storageKey: 'cubeshelf.v1.state',

  /* Storage limit choices (FoodSafety.gov, 1–2 months in the freezer) */
  shelfLife: {
    defaultMode: 'mo1',
    sourceLabel: 'FoodSafety.gov — Children Under Five · Homemade baby foods: 1–2 days in the fridge · 1–2 months in the freezer',
    sourceUrl: 'https://www.foodsafety.gov/people-at-risk/children-under-five',
    options: [
      { mode: 'mo1', label: '30 days (1 mo · Best quality)', main: '30 days', sub: '1 mo · Best quality', days: 30, red: 5, amber: 10 },
      { mode: 'mo2', label: '60 days (2 mo · FoodSafety.gov)', main: '60 days', sub: '2 mo · FoodSafety.gov', days: 60, red: 7, amber: 14 },
      { mode: 'd14', label: '14 days (Short)', main: '14 days', sub: 'short storage', days: 14, red: 2, amber: 4 }
    ]
  },

  /* Cube size units — gramsPer converts each unit to grams */
  units: {
    defaultUnit: 'oz',
    gramsPer: { oz: 30, tbsp: 15, g: 1 },
    options: [
      { unit: 'oz', label: 'oz', hint: '1 oz ≈ 30 g' },
      { unit: 'tbsp', label: 'tbsp', hint: '1 tbsp ≈ 15 g' },
      { unit: 'g', label: 'g', hint: 'grams · 1 oz ≈ 30 g' }
    ]
  },

  /* FDA Top 9 major food allergens */
  allergens: [
    { key: 'milk', name: 'Milk', emoji: '🥛' },
    { key: 'egg', name: 'Egg', emoji: '🥚' },
    { key: 'peanut', name: 'Peanut', emoji: '🥜' },
    { key: 'tree_nuts', name: 'Tree nuts', emoji: '🌰' },
    { key: 'soy', name: 'Soy', emoji: '🫘' },
    { key: 'wheat', name: 'Wheat', emoji: '🌾' },
    { key: 'fish', name: 'Fish', emoji: '🐟' },
    { key: 'shellfish', name: 'Shellfish', emoji: '🦐' },
    { key: 'sesame', name: 'Sesame', emoji: '🥯' }
  ],

  /* Texture / stage tags (Baby-Led Weaning friendly) */
  textures: [
    { key: 'puree', label: 'Purée', emoji: '🥣' },
    { key: 'mashed', label: 'Mashed', emoji: '🥔' },
    { key: 'finger', label: 'Finger food (BLW)', emoji: '✋' }
  ],

  /* Overseas affiliate slot — off until a link is approved (tips only) */
  affiliate: {
    enabled: false,
    badge: 'Prep check',
    title: 'Get your freezer labels ready',
    lead: 'Once the cubes add up, a name and a date on each one make the next batch easy to pull.',
    tips: [
      'Freeze in single-serving cubes (about 1 oz / 15–30 g) and always write the date.',
      'Clear-lid containers or freezer bags make first-in, first-out simple.',
      'Use a permanent marker or waterproof labels so they do not smear in the freezer.',
      'Once a cube is thawed, do not refreeze it — use it that day.'
    ],
    ctaLabel: 'Shop freezer essentials',
    url: '',
    disclosure: 'As an affiliate, CubeShelf may earn a small commission from qualifying purchases.'
  },

  /* Printable labels & weekly menu sheet PDF slot — optional extra link */
  guide: {
    enabled: false,
    showPlaceholder: true,
    badge: 'Printable',
    title: 'Printable cube labels & weekly menu sheet (PDF)',
    description: 'Labels for freezer cubes and a one-week menu sheet to print at home.',
    placeholderNote: 'Tip: the Freezer tab has a Print labels button that prints labels for the cubes in your freezer right now.',
    url: '',
    ctaLabel: 'View printable PDF',
    rel: 'noopener'
  }
};

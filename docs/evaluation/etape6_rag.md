# Étape 6 — Évaluation du RAG (recall@4)

Date : 2026-12-04 · embeddings : `bge-m3` (Ollama) · index : `cnp_manuels` · top-k : 4 · durée : 17 s

Questions : `backend/tests/data/rag_eval_questions.json` (50 questions du programme, 10 hors programme). Régénérer ce rapport (backend arrêté) :
`cd backend ; .\.venv\Scripts\python -m scripts.eval_rag`.

**Recall@4** : part des questions dont au moins une leçon pertinente figure parmi les 4 leçons retenues. **Pertinente** : fragment de la bonne matière contenant au moins un mot de chaque groupe de mots-clés de la question (règle relisible, voir le détail). Même recherche que le chat : niveau ≤ celui de l'enfant, pas de filtre de langue.

## Critère de l'étape 6

- Recall@4 avec le seuil actuel (0.55) : **0.80** (attendu ≥ 0.7) → **atteint**
- Recall@4 sans seuil (classement seul) : 0.94
- Leçon citée à l'enfant pertinente : 0.85 (parmi les réponses avec citation)
- Citations avec un titre de leçon vérifié : 0.51 (les autres citent le manuel et la page) ; titre cohérent avec la question : 0.71 (contient un mot-clé de la question)
- Questions hors programme qui reçoivent quand même une leçon : 0.30

## Calibrage du seuil

| Seuil | Recall@4 | MRR | Précision@4 | Sans leçon | Citation pertinente | Hors programme avec leçon |
|---:|---:|---:|---:|---:|---:|---:|
| 0.00 | 0.94 | 0.87 | 0.69 | 0.00 | 0.82 | 1.00 |
| 0.45 | 0.92 | 0.85 | 0.70 | 0.02 | 0.82 | 0.80 |
| 0.50 | 0.88 | 0.82 | 0.73 | 0.04 | 0.81 | 0.40 |
| 0.52 | 0.88 | 0.82 | 0.75 | 0.08 | 0.85 | 0.40 |
| 0.55 | 0.80 | 0.74 | 0.76 | 0.18 | 0.85 | 0.30 |
| 0.58 ◀ | 0.78 | 0.74 | 0.79 | 0.18 | 0.85 | 0.20 |
| 0.60 | 0.68 | 0.64 | 0.81 | 0.30 | 0.86 | 0.20 |
| 0.65 | 0.32 | 0.29 | 0.75 | 0.66 | 0.76 | 0.00 |

◀ seuil le plus haut qui garde recall@4 ≥ 0.7 (ou, à défaut, le meilleur rappel) : **0.58**.

## Par langue et par matière

| Langue de la question | Questions | Recall@4 sans seuil | Recall@4 seuil 0.55 |
|---|---:|---:|---:|
| ar | 25 | 0.96 | 0.88 |
| fr | 25 | 0.92 | 0.72 |

| Matière attendue | Questions | Recall@4 sans seuil | Recall@4 seuil 0.55 |
|---|---:|---:|---:|
| eveil_scient | 39 | 0.95 | 0.85 |
| mathematique | 6 | 1.00 | 0.83 |
| sociales_isl | 4 | 0.75 | 0.25 |
| svt | 1 | 1.00 | 1.00 |

## Latence de la recherche (vectorisation CPU + Qdrant, modèle chargé)

Médiane 212 ms · max 250 ms

## Détail des questions du programme

✓ = pertinente selon la règle. Score = cosinus bge-m3. « Fragments » = fragments pertinents accessibles à ce niveau dans tout le corpus.

| Id | Niv. | Question | Fragments | Leçons retrouvées (score, niveau, matière, titre) |
|---|---|---|---:|---|
| q01 | 3e | ماذا يحتاج النبات لينمو؟ | 6 | ✓ 0.62 3e eveil_scient حاجة النبات إلى الغذاء<br>✗ 0.61 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.60 3e eveil_scient حاجة النبات إلى الغذاء<br>✗ 0.57 3e mathematique رياضيات |
| q02 | 4e | De quoi une plante a besoin pour vivre ? | 6 | ✓ 0.64 3e eveil_scient حاجة النبات إلى الغذاء<br>✓ 0.63 3e eveil_scient حاجة النبات إلى الغذاء<br>✗ 0.60 4e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.58 1e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q03 | 3e | كيف تتكاثر النباتات؟ | 13 | ✓ 0.71 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.63 3e eveil_scient حاجة النبات إلى الغذاء<br>✓ 0.63 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.62 3e eveil_scient التكاثر عند الثبات |
| q04 | 3e | Comment naissent les bébés des animaux ? | 18 | ✓ 0.61 3e eveil_scient التكاثر عند الحيوانات الولودة<br>✓ 0.61 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.59 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.59 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q05 | 3e | ما هي مصادر غذائنا؟ | 5 | ✓ 0.61 3e eveil_scient مصادر الاعدية : مصدر نباتى - مصدر حبوانى<br>✓ 0.61 3e eveil_scient التغذية<br>✗ 0.60 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.58 1e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q06 | 4e | D'où viennent nos aliments ? | 12 | ✓ 0.61 4e eveil_scient عصادر الأغذية<br>✓ 0.59 4e eveil_scient مصادر الأغذية<br>✓ 0.58 4e eveil_scient مصادر الأغذية<br>✗ 0.57 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q07 | 3e | ما هي حالات المادة؟ | 11 | ✓ 0.70 3e eveil_scient حالات المادة ب الطبيعة<br>✓ 0.66 3e eveil_scient حالات المادة في الطبيعة<br>✓ 0.65 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.59 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q08 | 3e | Pourquoi les objets tombent par terre ? | 7 | ✓ 0.61 3e eveil_scient سقوط الأجسام<br>✓ 0.56 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.53 3e education_ar الدليل المرجعي في التربية التقنية<br>✓ 0.52 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q09 | 3e | ما هي أنواع الطاقة؟ | 4 | ✓ 0.69 3e eveil_scient أنواع الطاقة<br>✗ 0.62 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.56 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.55 2e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q10 | 4e | ما هي حواسنا الخمس؟ | 85 | ✓ 0.54 4e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.54 4e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.52 4e eveil_scient الحواس وأعضاء الحس<br>✓ 0.52 4e eveil_scient الحواس ودورها في اكتشاف العالم الخارجي.… |
| q11 | 4e | Comment protéger mes oreilles du bruit ? | 33 | ✓ 0.58 4e eveil_scient الأمراض الجرثومية التي يمكن أن تصيب الع…<br>✓ 0.58 4e eveil_scient حماية السمح والإبصار من المؤثرات المزعحة<br>✓ 0.57 4e eveil_scient الأمراض الجرثومية التي يمكن أن تصيب الع…<br>✓ 0.57 4e eveil_scient التأثيرات السلبية على حاستى السمح والإب… |
| q12 | 4e | لماذا يجب أن نحمي أعيننا؟ | 54 | ✓ 0.60 4e eveil_scient الأمراض الجرثومية التي يمكن أن تصيب الع…<br>✓ 0.59 4e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.58 4e eveil_scient وظائف الحلد ووقايته<br>✗ 0.58 4e eveil_scient وظائف الحلد ووقايته |
| q13 | 4e | ما هي أنواع الأسنان؟ | 36 | ✓ 0.70 4e eveil_scient أنواع الأسنان ووظائفها<br>✓ 0.68 4e eveil_scient أنواع الأسنان ووظائفها<br>✓ 0.63 4e eveil_scient أنواع الأسنان ووظائفها<br>✓ 0.63 4e eveil_scient التغذية |
| q14 | 4e | Comment garder des dents en bonne santé ? | 35 | ✓ 0.65 4e eveil_scient وقاية الأسنانت<br>✓ 0.65 4e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.63 4e francais Les jeunes hommes et les jeunes filles<br>✓ 0.62 4e eveil_scient وقاية الأسنانت |
| q15 | 4e | ماذا يحدث للطعام داخل جسمي؟ | 39 | ✓ 0.61 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.61 4e eveil_scient عسار الأغذية وتحولها داخل الأنبوب القضم…<br>✗ 0.58 1e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.58 1e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q16 | 4e | Comment les poissons respirent sous l'eau ? | 19 | ✓ 0.62 4e eveil_scient أعضاء التنفس لدى بعص الحيوانات (الخلاصم…<br>✓ 0.62 4e eveil_scient أعضاء التنفس لدى بعض الحيوانات (الغلاصم…<br>✓ 0.61 4e eveil_scient أعضاء التنفس لدى بعض الحيوانات (الغلاصم…<br>✓ 0.60 4e eveil_scient أعضاء التنفس لدى بعض الحيوانات (الغلاصم… |
| q17 | 4e | Comment se déplacent les animaux ? | 85 | ✓ 0.72 4e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.69 3e eveil_scient التنقل جوا<br>✓ 0.69 4e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.69 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q18 | 4e | كيف نعرف أن الهواء موجود؟ | 52 | ✓ 0.72 4e eveil_scient تحرف الهواء<br>✓ 0.70 4e eveil_scient إثبات وجود الهواء<br>✓ 0.69 4e eveil_scient تعرف الهواء<br>✓ 0.67 4e eveil_scient إثبات وجود الهواء |
| q19 | 4e | Qu'est-ce qui pollue l'air ? | 20 | ✓ 0.64 4e eveil_scient تلوث الهواء<br>✓ 0.64 4e eveil_scient تلوث الهواء<br>✓ 0.63 4e eveil_scient تلوث الهواء<br>✓ 0.62 4e eveil_scient تلوث الهواء |
| q20 | 4e | ما الفرق بين الناقل الحراري والعازل الحراري؟ | 20 | ✓ 0.68 4e eveil_scient الناقل الحراري والعازل الحراري<br>✓ 0.64 4e eveil_scient الناقل الحراري والعازل الحراري<br>✓ 0.63 4e eveil_scient الناقل الحراري والعازل الحراري<br>✓ 0.62 4e eveil_scient الاستغلال النفعي للتاقل الحراري والعازل… |
| q21 | 4e | À quoi sert un thermomètre ? | 27 | ✓ 0.60 4e eveil_scient المحرار واستحماله في بعهن التطبيقات<br>✓ 0.59 4e eveil_scient حاسة اللمس وسيلة تقريبية لقيس<br>✓ 0.58 4e eveil_scient المحرار واستحماله في بعهن التطبيقات<br>✓ 0.58 4e eveil_scient حاسة اللمس وسيلة تقريبية لقيس |
| q22 | 4e | C'est quoi l'eau qui s'évapore ? | 17 | ✓ 0.54 3e eveil_scient تحولات المادة : التبخر» الغليان<br>✓ 0.54 3e eveil_scient المادة<br>✗ 0.53 4e eveil_scient إثبات وجود الهواء<br>✗ 0.52 3e eveil_scient المادة |
| q23 | 5e | ما فائدة الهيكل العظمي؟ | 42 | ✓ 0.68 5e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.61 5e eveil_scient عدد<br>✓ 0.60 5e eveil_scient جسم الإنسان<br>✓ 0.59 5e eveil_scient الهيكل العظمي للإنسان - أنواع العظام |
| q24 | 5e | Comment bougent nos muscles ? | 57 | ✓ 0.61 5e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.59 5e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.58 5e eveil_scient جسم الإنسان<br>✓ 0.58 5e eveil_scient جسم الإنسان |
| q25 | 5e | كيف نتنفس؟ | 48 | ✗ 0.67 1e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.67 2e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.65 4e eveil_scient الركتان عند الخروف : التتض الرثوي<br>✓ 0.65 5e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q26 | 5e | Comment allumer une lampe avec une pile ? | 53 | ✓ 0.52 5e eveil_scient الوحدة 3 : الكهرباء<br>✓ 0.51 5e eveil_scient الكهرباء<br>✓ 0.51 5e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.51 5e francais مدونة القسم في اللغة الفرنسية |
| q27 | 5e | ما هي المواد الناقلة للكهرباء؟ | 20 | ✓ 0.65 5e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.65 4e eveil_scient الناقل الحراري والعازل الحراري<br>✓ 0.65 4e eveil_scient الناقل الحراري والعازل الحراري<br>✓ 0.63 5e eveil_scient الكهرباء |
| q28 | 5e | C'est quoi une chaîne alimentaire ? | 16 | ✓ 0.53 5e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.50 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.49 4e eveil_scient مصادر الأغذية<br>✓ 0.49 5e eveil_scient الوسط البيثي |
| q29 | 5e | كيف يتكون الظل؟ | 22 | ✓ 0.60 5e eveil_scient الضوء<br>✓ 0.57 5e eveil_scient الضوء<br>✓ 0.57 5e eveil_scient الضوء<br>✓ 0.56 5e eveil_scient الضوء |
| q30 | 5e | Pourquoi le sang circule dans le corps ? | 44 | ✓ 0.69 5e eveil_scient جسم الإنسان<br>✓ 0.63 5e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.61 5e eveil_scient الوحدة 2 : جسم الإنسان<br>✗ 0.58 1e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q31 | 6e | لماذا يحتاج الإنسان إلى الهواء؟ | 170 | ✓ 0.69 6e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.69 6e eveil_scient المحتوى الهواء ضروري لحياة الإنسان والح…<br>✓ 0.67 6e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.64 6e eveil_scient العين و الضوء |
| q32 | 6e | Pourquoi le feu a besoin d'air ? | 50 | ✓ 0.61 6e eveil_scient الهواء والتنفس<br>✓ 0.61 6e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.60 6e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.60 6e eveil_scient المحتوى الهواء ضروري لحياة الإنسان والح… |
| q33 | 6e | كيف أعالج جرحا صغيرا؟ | 41 | ✓ 0.63 6e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.58 6e eveil_scient الهواء والتنفس<br>✓ 0.57 6e eveil_scient المفاهيم / تطهير الجرح المداواة المصل<br>✓ 0.55 6e eveil_scient الهواء والتنفس |
| q34 | 6e | Quels aliments donnent de l'énergie ? | 18 | ✗ 0.63 6e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.63 6e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.61 6e eveil_scient 4 أستنتج . 2<br>✗ 0.61 6e eveil_scient © ب - أقرا الجمل وأكملها شفويا بما يناس… |
| q35 | 6e | ما هي الجراثيم؟ | 59 | ✓ 0.60 6e eveil_scient الهواء والتنفس<br>✓ 0.56 6e eveil_scient الهواء والتنفس<br>✗ 0.56 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.55 6e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q36 | 8e | Comment les plantes boivent l'eau ? | 138 | ✓ 0.66 5e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.65 5e eveil_scient الوسط البيئى : التغذية عند النبات<br>✓ 0.64 8e svt الدرس 1 تغطية حاجة النبات الأخضر للماء /<br>✓ 0.63 8e svt الدرس 1 تغطية حاجة النبات الأخضر للماء |
| q37 | 8e | كيف تتكاثر النباتات الزهرية؟ | 26 | ✗ 0.69 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.69 8e svt علوم الحياة والأرض<br>✗ 0.67 6e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.63 7e svt علوم الحياة والأرض |
| q38 | 8e | ماذا تأكل الحيوانات؟ | 107 | ✗ 0.68 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✓ 0.67 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.67 6e eveil_scient © ب - أقرا الجمل وأكملها شفويا بما يناس…<br>✓ 0.64 8e svt الدرس 2 : سين الإنتاج الحيواني بالتأثير… |
| q39 | 7e | Qu'est-ce que la vitesse ? | 10 | ✗ 0.51 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.50 4e eveil_scient أنماط التنقل عند الحيوات ( برا - بحرا -…<br>✗ 0.49 4e eveil_scient الدليل المرجعي في الإيقاظ العلمي<br>✗ 0.48 3e eveil_scient الدليل المرجعي في الإيقاظ العلمي |
| q40 | 8e | C'est quoi la masse volumique ? | 35 | ✓ 0.68 8e physique العلوم الفيزيائية<br>✓ 0.67 8e physique العلوم الفيزيائية<br>✓ 0.65 8e physique العلوم الفيزيائية<br>✓ 0.64 8e physique Nature |
| q41 | 6e | من هو حنبعل؟ | 2 | ✗ 0.54 6e education_ar حنبعل<br>✗ 0.51 6e education_ar حنبعل<br>✗ 0.48 6e education_ar حنبعل<br>✗ 0.46 6e education_ar حنبعل |
| q42 | 5e | Qui a fondé Carthage ? | 19 | ✓ 0.42 5e sociales_isl المواد الإجتماعية<br>✗ 0.42 5e sociales_isl المواد الإجتماعية<br>✓ 0.41 5e sociales_isl المواد الإجتماعية<br>✓ 0.37 5e sociales_isl المواد الإجتماعية |
| q43 | 7e | من هم الفينيقيون؟ | 6 | ✓ 0.49 7e sociales_isl المواد الاجتماعية<br>✗ 0.44 7e arabe الأنيس - نصوص<br>✗ 0.39 4e francais فرنسية_قراءة<br>✗ 0.39 7e sociales_isl المواد الاجتماعية |
| q44 | 6e | Comment est le climat en Tunisie ? | 20 | ✓ 0.59 6e sociales_isl التاريخ والجغرافيا<br>✓ 0.59 6e sociales_isl التاريخ والجغرافيا<br>✓ 0.55 6e sociales_isl التاريخ والجغرافيا<br>✗ 0.54 6e anglais Lesson 5 : Customs and habits |
| q45 | 5e | C'est quoi une fraction ? | 39 | ✗ 0.51 5e mathematique « الأعداد العشرية<br>✓ 0.50 4e mathematique الدليل المرجعي في الرياضيات<br>✗ 0.50 5e mathematique « الأعداد العشرية<br>✗ 0.49 5e mathematique « الأعداد العشرية |
| q46 | 5e | كيف أحسب محيط المستطيل؟ | 42 | ✓ 0.68 5e mathematique الدليل المرجعي في الرياضيات<br>✗ 0.67 5e mathematique مدونة القسم في الرياضيات<br>✓ 0.66 4e mathematique الدليل المرجعي في الرياضيات<br>✗ 0.65 4e mathematique رياضيات |
| q47 | 6e | Comment on calcule l'aire d'un carré ? | 98 | ✗ 0.58 6e mathematique مدونة القسم في الرياضيات<br>✗ 0.58 6e mathematique مدونة القسم في الرياضيات<br>✗ 0.58 6e mathematique الرياضيات<br>✓ 0.57 5e mathematique الدليل المرجعي في الرياضيات |
| q48 | 5e | ما هي الأعداد العشرية؟ | 98 | ✗ 0.67 2e mathematique Guide méthodologique_Math<br>✓ 0.64 5e mathematique « الأعداد العشرية<br>✓ 0.64 5e mathematique « الأعداد العشرية<br>✓ 0.62 5e mathematique « الأعداد العشرية |
| q49 | 3e | Comment faire une multiplication ? | 54 | ✓ 0.63 3e mathematique الدليل المرجعي في الرياضيات<br>✗ 0.63 3e mathematique مدونة القسم في الرياضيات<br>✓ 0.59 3e mathematique رياضيات<br>✗ 0.58 1e mathematique Guide méthodologique_Math |
| q50 | 6e | ما هي الزاوية القائمة؟ | 29 | ✓ 0.63 3e mathematique مدونة القسم في الرياضيات<br>✓ 0.59 3e mathematique رياضيات<br>✓ 0.59 3e mathematique رياضيات<br>✓ 0.59 3e mathematique مدونة القسم في الرياضيات |

## Questions hors programme (aucune leçon attendue)

| Id | Question | Meilleur score | Leçon la plus proche |
|---|---|---:|---|
| h01 | Raconte-moi une blague | 0.60 | دروب الحوار_عربية |
| h02 | Quelle est ta couleur préférée, Kotty ? | 0.45 | J’apprends le français - Je joue et je projette -… |
| h03 | Bonjour Kotty, ça va ? | 0.45 | Arabia Tamarine 2B |
| h04 | Quel est le meilleur jeu vidéo ? | 0.46 | lesson, a game serves as a wrap up activity where… |
| h05 | Raconte-moi une histoire de dragon | 0.53 | ينابيع الكتابة - تمارين (Partie 2) |
| h06 | ما هو أفضل رسم متحرك؟ | 0.46 | مدونة القسم في الرياضيات |
| h07 | أحكي لي نكتة | 0.60 | دروب الحوار_عربية |
| h08 | مرحبا كوتي، كيف حالك؟ | 0.45 | ينابيع الكتابة - تمارين (Partie 2) |
| h09 | من هو أفضل لاعب كرة قدم؟ | 0.42 | الدليل المرجعي في التربية التكنولوجية |
| h10 | ما اسم قطتك؟ | 0.57 | الدليل المرجعي في تدريس اللغة الفرنسية |

## Limites

- **Jugement par règle.** Un fragment qui cite le mot-clé sans traiter le sujet compte comme pertinent, et une bonne leçon dont l'OCR a abîmé les mots-clés compte comme ratée. Le détail ci-dessus permet de vérifier à la main.
- **Questions écrites par l'équipe** à partir du sommaire des manuels, pas par des enfants : à compléter par de vraies questions et à faire relire (arabe).
- **Pas de derja** dans ce jeu pour l'instant.
- **Titres de chapitre.** Quand l'OCR rate un titre, la leçon suivante héritait du précédent (le squelette rangé sous « الضوء »). Depuis l'étape 6, `rag/chunk.py` ne garde un titre que près de sa page ou si le texte reprend ses mots (≈ 2 fragments titrés sur 3 perdent leur titre) ; sans titre vérifié, l'enfant voit « D'après ton manuel : …, page N ». La colonne « Citation pertinente » juge le texte cité, « titre cohérent » son titre.
- **Hors programme.** Les scores bge-m3 des questions de bavardage (blague : 0,60) recouvrent ceux des vraies leçons (0,50–0,72) : aucun seuil ne les sépare sans perdre des leçons. Kotty ignore une leçon hors sujet (consigne du prompt), mais une source peut encore être citée.

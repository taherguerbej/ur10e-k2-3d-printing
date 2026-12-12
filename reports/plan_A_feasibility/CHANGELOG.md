# Journal des modifications du rapport

## Révision du 12 décembre 2026

Origine : relecture externe du rapport du 11 décembre et points ajoutés par l'équipe.
Sauvegarde de la version précédente : `../plan_A_feasibility_backup_2026-12-12/` (sources et `report.pdf`, 58 pages),
et l'archive `../plan_A_feasibility_backup_2026-12-12/plan_A_feasibility_2026-12-11.zip`.
Nouvelle version : 59 pages.

**Inchangés** : la structure des chapitres, toutes les figures sauf la 18.1, le contenu scientifique et tous les résultats numériques.
Aucune simulation n'a été relancée et aucun logiciel n'a été modifié. La comparaison automatique des nombres entre l'ancien
et le nouveau PDF ne montre que des numéros de page déplacés et les valeurs ajoutées listées ci-dessous.

| # | Endroit (page de la nouvelle version) | Avant | Après | Fichier |
|---|---|---|---|---|
| 1 | Exigences, tableau 1.2 (p. 5) | Sécurité : « aucun incident possible par défaut logiciel » | **Objectif de conception** : un défaut logiciel isolé ne doit pas conduire à une situation dangereuse ; protections ultimes matérielles indépendantes du PC ; *non acquis*, à confirmer par l'analyse de risques et les essais | `chapters/01_introduction.tex` |
| 2 | Vue d'ensemble, encadré « L'idée en trois phrases » (p. 1) | arrête les deux machines « au moindre écart » | les arrête dès qu'un écart dépasse les seuils de surveillance définis (renvoi au tableau 11.2) | `chapters/00_vue_ensemble.tex` |
| 3 | Robustesse, § 15.1 (p. 38) et légende de la figure 15.2 (p. 37) | « le bras reste maîtrisé » ; 19 mm sans explication | Comportement observé en simulation : robot vu à l'arrêt 73 ms après la détection, 0,12 mm parcourus ensuite. Ce n'est pas une preuve de sécurité physique. Les 19 mm sont le trajet **sans extrusion**, du dernier pas de la carte (≈ 0,6 s après la coupure) à l'arrêt, mesuré comme le plus grand écart buse–matière. Ce n'est ni la distance d'arrêt ni la course totale. Valeurs tirées de `faults_ursim.json`, scénario `board_link_lost` | `chapters/15_robustesse.tex` |
| 4 | Discussion, encadré B3 (p. 40) | « Tous les autres points se règlent avec du temps, un câble ou une pièce » | B3 est le **test décisif précoce**. Il exige d'abord l'identification électrique (B1), le brochage vérifié (B2), la sortie du bootloader (B6) et la communication avec la carte (B4) | `chapters/16_discussion.tex` |
| 5 | Discussion, **nouveau tableau 16.4** (p. 40) | — | Résultats qui conduiraient à abandonner le plan A : B1/B2 (incompatibilité électrique), B3, **B4 (pas de communication fiable entre Klipper standard et le micrologiciel d'usine)**, B5 (coupure de chauffe non fiable), B6 | `chapters/16_discussion.tex` |
| 6 | Discussion, § 16.3 réécrit, **nouveau tableau 16.5** (p. 41) | « Conditions avant de bouger un vrai bras » : liste de 4 points | **Base logicielle** gelée pour les étapes 0 à 10 (branche `feature/k2-integration`, version `0f33606`). **Développements restants avant le robot réel** : pilote UR ≥ 2.14 et tests de non-régression ; étalonnage mesuré du bras ; TCP de la buse et plateau mesurés ; horodatages RTDE natifs ; détection plus rapide de la perte de liaison série (à étudier). Le PC préparé et l'étalonnage de la cellule sont conservés | `chapters/16_discussion.tex` |
| 7 | Achats, tableau 17.1 (p. 42) | carte d'adaptation absente de la nomenclature | Ligne ajoutée : carte d'adaptation `4004010288` et son câble, **seulement si absents** de la tête récupérée, prix à vérifier, étape 4 | `chapters/17_achats.tex` |
| 8 | Achats, texte sous le tableau 17.2 (p. 43) | — | La carte d'adaptation est ajoutée à la liste de ce que le sous-total ne couvre pas | `chapters/17_achats.tex` |
| 9 | Achats, **nouveau § 17.2** (p. 43) | — | Liste de contrôle avant la première commande : laboratoire, moteur et câbles, tête et carte d'adaptation, fournisseurs et livraison, commande de la carte `4002010056`, extrudeur différé jusqu'à la réussite de B3 | `chapters/17_achats.tex` |
| 10 | Figure 18.1 (p. 44) | Étape 12 « Première impression » en vert (= « sans alimentation ») ; flèche verte | Étape 12 en bleu sur fond orange (robot et chauffe), légende complétée, flèche bleue comme les autres | `figures/architecture/fig-etapes.tex` |
| 11 | Protocole, actions immédiates (p. 45) | « décider de l'achat de la carte » | renvoi à la liste de contrôle du § 17.2 | `chapters/18_protocole.tex` |
| 12 | Introduction, § 1.1 (p. 4) | « La qualité dépend d'une seule règle simple » | La qualité dépend de la température, de l'adhérence, du refroidissement et du matériau. La règle du débit est **centrale pour ce projet** | `chapters/01_introduction.tex` |
| 13 | Conclusion (p. 45–46) | incertitudes sans la compatibilité électrique ni la communication | Ajout de la compatibilité électrique et de la communication avec le micrologiciel d'usine. Renvois aux tableaux 16.4 et 16.5. Achat de la carte conditionné à la liste de contrôle | `chapters/19_conclusion.tex` |
| 14 | Page de titre | « état des résultats au 11 décembre 2026 » | Ligne ajoutée : « révision du 12 décembre 2026 » | `chapters/front.tex` |

### Vérifications faites
- Compilation `make` sans erreur. Aucune référence ni citation non définie, aucun « ?? » dans le PDF.
- Deux avertissements restent, déjà présents dans la version du 11 décembre : la forme de police `T1/lmr/bx/sc`
  et une destination `page.1` en double (page de titre et numérotation romaine).
- Pages modifiées relues sur rendu : 1, 4–5, 37–38, 40–46. Les tableaux 16.4, 16.5 et 17.1 et la figure 18.1 s'affichent correctement.
- Listes des tableaux et des figures à jour (deux nouveaux tableaux : 16.4 et 16.5).

## Révision du 12 décembre 2026 (b) : décisions de l'équipe

Décisions confirmées par l'équipe le 12 décembre 2026 :
1. La version `0f33606` de `feature/k2-integration` est la **référence de la campagne de simulation terminée**. Les adaptations au matériel, les mises à jour et les améliorations ultérieures restent permises.
2. **Le plan A est maintenu pendant toute la mise en œuvre.** Un essai en échec déclenche une investigation et des corrections, pas l'abandon de la stratégie.
   Aucune carte n'est reprogrammée pendant le protocole de caractérisation initial. Une modification du micrologiciel ou un remplacement de l'électronique pourra être étudié plus tard, par une procédure séparée approuvée par le laboratoire.
   Un problème électrique ou de sécurité non résolu bloque les opérations concernées jusqu'à sa correction.

| # | Endroit (page) | Avant | Après | Fichier |
|---|---|---|---|---|
| 15 | § 3.3 Décision (p. 7) | « Le plan A est prioritaire » ; plan B présenté comme l'alternative | Plan A retenu et maintenu pendant toute la mise en œuvre ; plans B et C documentés mais **pas des replis automatiques** ; un changement de stratégie demande une décision explicite de l'équipe et des encadrants | `chapters/03_strategies.tex` |
| 16 | Figure 3.1 (p. 8) | « Portes de décision entre les plans » : un « non » mène au plan B puis au plan C | « Portes de décision du plan A » : chaque « non » mène à une boucle « investiguer, corriger, refaire ». B1/B2 en échec bloque la mise sous tension. Procédure séparée possible plus tard | `figures/architecture/fig-portes-plans.tex` |
| 17 | Encadré après la figure 3.1 (p. 8) | « Indépendance du plan B » | « Moteur K2 et commande intégrée » : changer seulement la carte peut ne pas suffire si B3 échoue ; le raisonnement technique est conservé | `chapters/03_strategies.tex` |
| 18 | Électrique, microcontrôleur | « aucune reprogrammation » | « aucune reprogrammation pendant la caractérisation initiale » | `chapters/07_electrique.tex` |
| 19 | Encadré B3 et § 16.2 (p. 41) | « peut condamner la tête K2 native » ; « B3 n'est pas le seul point qui peut arrêter le plan A » | B3 vérifie le point le plus incertain ; un échec déclenche une investigation. Paragraphes ajoutés sur le maintien du plan A et sur le micrologiciel | `chapters/16_discussion.tex` |
| 20 | Tableau 16.4 (p. 42) | « Résultats qui conduiraient à abandonner le plan A » ; B4 → « plan A abandonné » | « Résultats défavorables : opérations bloquées et actions correctives ». Trois colonnes : résultat, opérations bloquées, corrections. B1/B2 et B5 bloquent la mise sous tension ou la chauffe | `chapters/16_discussion.tex` |
| 21 | § 16.3 Base logicielle (p. 42) | « gelée comme référence » ; seules des corrections permises | Référence de la campagne de simulation et point de départ des essais sur banc ; adaptations, mises à jour et améliorations permises, chacune dans une nouvelle version et suivie d'une reprise des tests | `chapters/16_discussion.tex` |
| 22 | Figure 17.1 | « échec : plan B, la dépense s'arrête ici » | « échec : investiguer et corriger ; l'extrudeur attend » | `figures/architecture/fig-achats.tex` |
| 23 | Encadré du ch. 18 et tableau 18.1 | « Aucune carte n'est reprogrammée » ; étapes 7–8 : « fin de cette voie » | Pas de reprogrammation pendant le protocole initial ; procédure séparée possible plus tard ; un échec bloque jusqu'à correction. Étapes 7–8 : « toute chauffe bloquée jusqu'à correction » | `chapters/18_protocole.tex` |
| 24 | Figure 18.1 | « sinon : plan B » | « non : investiguer, corriger, refaire » | `figures/architecture/fig-etapes.tex` |
| 25 | Conclusion | « peuvent, à eux seuls, arrêter le plan A » | Un échec bloque les étapes concernées jusqu'à correction, sans remettre en cause le plan A ; `0f33606` = référence de la campagne | `chapters/19_conclusion.tex` |

Résultats numériques inchangés. Nouvelle version : 60 pages. Les pages citées dans la révision (a) se rapportent à la version de 59 pages ; à partir du chapitre 16, elles avancent d'une page.

## Révision du 12 décembre 2026 (c) : calendrier, organisation et transmission

| # | Endroit | Avant | Après | Fichier |
|---|---|---|---|---|
| 26 | Conclusion, avant « Perspectives » | aucun calendrier, aucune organisation de l'équipe | paragraphe « Suite du projet » : système fonctionnel pour la validation finale du vendredi 5 mars 2027, calendrier prévisionnel (décembre 2026, semaines 1–7 du 4 janvier au 19 février 2027, vacances du 22 au 26 février, semaine 8 du 1er au 5 mars), deux personnes, base technique pour les futurs groupes ; renvoi à la feuille de route | `chapters/19_conclusion.tex` |

Cohérent avec la feuille de route (`../plan_A_implementation_roadmap/`) et la documentation du dépôt (`k2_integration/PLAN_A_STATUS.md`, `k2_integration/docs/project_history.md`). Résultats numériques inchangés.

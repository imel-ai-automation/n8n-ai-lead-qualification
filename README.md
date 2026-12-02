# AI Lead Qualification | n8n + Gemma

**Étude de cas portfolio.** L’équipe commerciale reçoit des demandes de qualité inégale. Ce workflow les classe par priorité, les enregistre dans un CRM Google Sheets et notifie l’équipe par Gmail. Gemma tourne sur Ollama : le modèle ne reçoit que le texte de la demande, pas les champs de contact. Ce texte peut lui-même contenir des données personnelles ; Google Sheets et Gmail restent des services cloud.

```mermaid
flowchart LR
    A["POST authentifié"] --> B["Valider et normaliser"]
    B --> C["Chercher l’e-mail dans Sheets"]
    C -->|Doublon| D["409"]
    C -->|Nouveau| E["Gemma : clarté et adéquation"]
    E --> F["Score JavaScript : HOT, WARM ou COLD"]
    F --> G["Enregistrer : pending"]
    G --> H["Notifier par Gmail"]
    H --> I["Mettre à jour : sent"]
    I --> J["201"]
```

Le modèle évalue la **clarté** et l’**adéquation** séparément et répond selon un schéma JSON. Le score reste déterministe : budget /40, clarté /25, adéquation /20, urgence /15. À partir de 80, le prospect est HOT ; à partir de 45, WARM ; sinon COLD. Une demande vague ou hors périmètre reste COLD, quel que soit le total.

| Exemple fictif | Si Gemma classe la demande ainsi | Résultat |
| --- | --- | --- |
| Synchronisation de deux CRM, 5 000 €, 14 jours | Claire, forte adéquation | 100 · HOT |
| Automatisation de factures, 1 500 €, délai inconnu | Claire, forte adéquation | 70 · WARM |
| Jeu vidéo, 4 000 €, 7 jours | Claire, hors périmètre | 80 · COLD |

## Démo

[Vidéo de démonstration (27 s, MP4)](docs/demo/portfolio-demo.mp4) · [Exemple de réponse HTTP réelle (JSON)](docs/demo/exemple-http.json)

![Canevas n8n : webhook, qualification Gemma, routage et notifications](docs/demo/n8n-workflow.png)

![Résultats de l’exécution : dix-sept tests HTTP réussis](docs/demo/webhook-tests.png)

Captures issues d’une instance n8n isolée. L’appel au webhook et les codes HTTP sont réels ; les prospects sont fictifs et le CRM, Gmail et les réponses IA sont simulés dans cette démo. Les trois classifications Gemma ont été vérifiées séparément sur le modèle local.

## Installer

1. Importe [le workflow](workflows/ai-lead-qualification.json) dans n8n 2.x. Les tests utilisent n8n 2.49.9.
2. Sur **Lead Webhook**, sélectionne un identifiant **Header Auth** de nom d’en-tête `X-API-Key`. Génère sa valeur avec `openssl rand -hex 32` et garde-la dans n8n ou dans un gestionnaire de secrets.
3. Sur **Ollama Chat Model**, raccorde ton serveur Ollama et sélectionne un modèle Gemma disponible. L’export reprend `gemma4:e4b-mlx`, le modèle du projet original sur Mac. Si n8n est en conteneur, utilise l’adresse Ollama joignable depuis ce conteneur, pas son propre `localhost`.
4. Crée un tableur de test avec un onglet **Leads** et la ligne de [20 en-têtes](examples/crm-headers.csv). Sur **Look Up Lead**, **Save Qualified Lead** et **Mark Notification Sent**, sélectionne ce tableur et le même identifiant OAuth Sheets. Garde **email** comme colonne de correspondance et vérifie que le dernier nœud ne met à jour que `notification_status`. Pour reprendre un CRM à 19 colonnes, ajoute `notification_status` à la fin.
5. Sur **Notify Sales Team**, sélectionne un identifiant Gmail et remplace `sales@example.invalid` par une boîte interne de test. L’e-mail contient un résumé, pas les coordonnées du prospect.
6. Publie dans ton instance n8n uniquement quand tu es prêt à tester. Garde l’API derrière un accès privé ou un proxy HTTPS avec limitation de débit et de taille de requête. Publier ce dépôt Git n’expose aucun endpoint.

## API

`POST /webhook/ai-lead-qualification` avec `Content-Type: application/json` et `X-API-Key`. Champs : `name`, `email`, `company`, `budget` (nombre en EUR, ≥ 0), `request` et `deadline_days` (entier positif ou `null`). Voir [les entrées fictives](examples/leads.json).

| HTTP | Résultat |
| --- | --- |
| 201 | Prospect enregistré, notification confirmée par Gmail, statut CRM mis à jour. |
| 202 | Prospect enregistré, mais l’envoi ou la mise à jour de son statut n’a pas pu être confirmé. |
| 400 | Données invalides. |
| 401/403 | Clé d’API manquante ou refusée par n8n. |
| 409 | E-mail déjà présent, avant d’appeler le modèle. |
| 502/503 | Qualification, lecture CRM ou écriture CRM non confirmée. |

Le CRM est écrit **avant** l’envoi. En cas de 202, vérifie les lignes `pending` et les messages envoyés avant de relancer une notification : une panne peut survenir après la remise à Gmail. Le workflow ne relance pas automatiquement les opérations d’écriture. Après une erreur d’écriture CRM, vérifie le CRM avant de renvoyer la demande. Les réponses d’erreur ne renvoient ni données de prospect ni détails des fournisseurs. L’enregistrement des données d’exécution est désactivé dans l’export ; vérifie les réglages de ton instance et de son proxy avant tout usage réel.

**Limite connue :** la recherche et l’ajout dans Sheets ne sont pas atomiques. Deux demandes simultanées pour le même e-mail peuvent créer deux lignes. En production, utiliser une base avec contrainte unique et un mécanisme d’envoi idempotent.

## Tests reproductibles

```bash
docker pull n8nio/n8n:2.49.9
./tests/run-smoke.sh
```

Ce test lance une instance n8n jetable et n’ouvre son port que sur la boucle locale. Il exerce l’authentification, les validations, la normalisation, le score, les trois branches et les retours d’erreur via HTTP. Les services Ollama, Google Sheets et Gmail sont simulés ; aucun e-mail n’est envoyé et aucun CRM réel n’est modifié.

**Validation observée :** 17 assertions HTTP en isolation ont réussi. Un test séparé sur Ollama avec le vrai modèle Gemma local a également retrouvé les trois classifications attendues ci-dessus. L’intégration avec un vrai tableur et une vraie boîte Gmail n’a pas été rejouée pour cette version du webhook.

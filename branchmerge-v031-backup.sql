--
-- PostgreSQL database dump
--

\restrict mHChpxJBmX4wchGZH6Kpaa6p7Q5ID4F8yFkkDGuJWg5PHYEYAHl6zgXS48WogBR

-- Dumped from database version 16.16 (Debian 16.16-1.pgdg13+1)
-- Dumped by pg_dump version 16.16 (Debian 16.16-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: vector; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;


--
-- Name: EXTENSION vector; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION vector IS 'vector data type and ivfflat and hnsw access methods';


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: artifacts; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.artifacts (
    id bigint NOT NULL,
    branch_id bigint NOT NULL,
    parent_id bigint NOT NULL,
    problem text NOT NULL,
    cause text NOT NULL,
    fix text NOT NULL,
    evidence text NOT NULL,
    verification text NOT NULL,
    status text DEFAULT 'draft'::text NOT NULL,
    stale boolean DEFAULT false,
    conflict boolean DEFAULT false,
    embedding public.vector(1536),
    created_at timestamp with time zone DEFAULT now(),
    local_embedding public.vector(384),
    revalidated_at timestamp with time zone,
    revalidation_note text
);


ALTER TABLE public.artifacts OWNER TO postgres;

--
-- Name: artifacts_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.artifacts ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.artifacts_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: chats; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.chats (
    id bigint NOT NULL,
    title text NOT NULL,
    parent_id bigint,
    fork_id bigint,
    created_at timestamp with time zone DEFAULT now(),
    archived_at timestamp with time zone
);


ALTER TABLE public.chats OWNER TO postgres;

--
-- Name: chats_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.chats ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.chats_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: messages; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.messages (
    id bigint NOT NULL,
    chat_id bigint NOT NULL,
    role text NOT NULL,
    content text NOT NULL,
    CONSTRAINT messages_role_check CHECK ((role = ANY (ARRAY['user'::text, 'assistant'::text])))
);


ALTER TABLE public.messages OWNER TO postgres;

--
-- Name: messages_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.messages ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.messages_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Data for Name: artifacts; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.artifacts (id, branch_id, parent_id, problem, cause, fix, evidence, verification, status, stale, conflict, embedding, created_at, local_embedding, revalidated_at, revalidation_note) FROM stdin;
1	2	1	Explain that adding the Bearer token fixed the issue.\n	Not established	Edit this draft with the actual fix	Demo mode; no AI extraction performed	unverified	rejected	f	f	\N	2026-12-15 17:05:17.038508+00	\N	\N	\N
2	4	3	401 Unauthorized on protected endpoint	Missing Bearer prefix in Authorization header	Add Bearer prefix to Authorization header	User reported 401 error and after adding Bearer prefix received 200 OK	verified	merged	t	f	\N	2026-12-15 18:45:10.443675+00	[-0.046665896,0.106385075,-0.030810047,-0.02998638,-0.008202423,0.037039883,-0.019764233,-0.020307895,0.019303244,0.033355344,0.028570201,-0.08630823,0.060874518,0.028637493,0.05965819,-0.005585741,0.043581184,-0.025248243,-0.017765319,-0.028539844,0.0078564165,0.02748163,-0.07330351,0.07264579,0.06818799,-0.07243799,-0.03734783,0.020474752,-0.0026426213,0.05650231,0.004273716,-0.010325925,-0.071161434,-0.025764039,-0.013242054,-0.007845923,0.055264596,0.0385261,0.048633814,-0.07817734,-0.011807563,-0.011257158,-0.02499057,0.004641652,0.022740798,0.019754872,0.03686339,-0.014308475,0.01124942,-0.0057002543,0.087610595,-0.005478744,-0.015446961,0.022084564,-0.12714551,-0.026560605,-0.011603836,0.089113034,0.014855182,0.071891025,0.018518727,-0.10798605,0.025241945,-0.02625363,-0.044291545,-0.06648426,-0.011020201,-0.056512255,-0.016296208,0.06129919,0.032820407,0.04360175,-0.10983593,-0.030572798,0.05690343,0.07304265,-0.091148384,-0.02062333,0.020315506,-0.06965772,0.033277497,0.01114571,0.05036473,0.07384082,0.013147912,-0.027994681,-0.052713867,0.044437625,-0.065985285,0.023296837,0.04252409,-0.07189633,-0.034527928,0.004712115,-0.020885792,-0.018948497,-0.053355575,-0.015474306,-0.07626971,-0.023039667,-0.03399932,-0.061791215,-0.054816306,-0.03777222,0.072670326,0.0557057,0.06489422,-0.024730695,0.017057275,0.038820475,0.035793588,-0.022500675,-0.040814906,-0.03485517,-0.028283052,0.09156414,-0.08968605,-0.019260544,0.03913675,-0.092223644,-0.035095233,-0.05044342,0.02233789,0.05692789,-0.016681021,-0.058325574,0.023213008,4.826268e-33,-0.0028250106,0.06278363,0.03705804,0.023479098,-0.03322049,-0.000888533,0.061425544,-0.05181976,-0.0029992557,-0.0141063435,-0.021189608,-0.01611101,0.035973154,-0.01584213,-0.057592366,-0.041364864,0.0127829015,0.07751836,-0.020581873,0.046313222,0.009759486,0.0041829734,0.040992007,-0.036432512,-0.08776869,0.056026086,0.0073000863,-0.04546933,0.0098115215,0.029507061,-0.0016676049,0.045463588,0.096812725,0.05951045,0.002645249,0.028635466,0.10554642,-0.01214363,-0.030245375,-0.04520661,0.00192311,0.013539192,0.028540723,-0.019972853,-0.042532176,-0.034284975,-0.028285462,0.04052756,0.10106287,0.0465612,-0.15830535,0.016431205,0.06385917,-0.035537515,-0.0083185015,-0.047340017,-0.03581489,0.04462587,-0.052585363,-0.0758758,-0.01083089,0.06700419,-0.06532672,-0.03531655,0.004623714,-0.036593933,-0.001416343,0.0808023,-0.008252534,0.08882739,0.044304233,0.04552993,0.079673626,0.04338856,-0.05076684,-0.02480803,0.04986976,0.11890665,0.044678174,0.013702656,-0.014929506,-0.0025011597,-0.023197824,0.008595979,-0.053012893,0.015365646,-0.019723758,0.023411091,-0.012943095,-0.009048809,0.09267243,0.039808616,0.06452076,0.13727725,-0.080801725,-5.366806e-33,0.020268235,0.022852924,0.05057158,-0.015890459,0.08608185,-0.008401902,-0.009406803,0.034741927,-0.0372843,-0.0064221113,0.09137987,0.008088925,-0.057149034,0.06990819,-0.041222066,-0.14274095,-0.07194404,0.044489224,0.060781337,-0.026539804,-0.00879622,0.03424825,-0.033109907,-0.04674738,0.023208218,0.015258645,-0.056270417,0.03801165,-0.0817894,0.017798422,0.018804379,0.060148112,-0.048723545,0.022717586,-0.00097322353,-0.06148933,-0.03619524,0.11418,0.018447382,-0.067007504,-0.0051240036,-0.023876796,0.047800563,-0.0024972684,0.13884315,-0.007730049,0.04303463,-0.029524133,-0.0073676542,0.049703673,0.018677738,0.011105307,0.037415612,-0.010337272,-0.0271179,0.0057890955,0.023950422,0.0023471203,0.042369246,-0.06926203,0.04463784,0.007281889,0.015678057,0.08400341,0.028931368,0.026095027,-0.061001275,-0.040855914,-0.038815804,0.010883146,-0.09302559,-0.104182124,-0.018355865,0.0017387836,0.045751695,-0.05474257,-0.037901193,-0.08398658,0.015746128,0.011900527,-0.07680786,-0.047060154,-0.09684948,-0.012196732,0.09106036,0.023492163,-0.07172896,0.01833295,-0.01646637,0.06997452,-0.029425776,0.053682752,-0.045666095,0.02047386,0.003115243,-2.6193648e-08,0.07045722,0.02730232,-0.012552765,-0.018290376,0.035543203,0.021972958,-0.0224812,-0.097528525,-0.02446491,-0.05614629,-0.06999808,-0.04956975,-0.012617558,-0.039013293,-0.012253965,-0.07702974,-0.020656198,-0.019146048,-0.029307846,-0.108107515,-0.06814408,-0.008129317,0.04411559,-0.09258013,-0.092583336,0.06703745,0.03827295,0.08412471,0.07812882,0.0117286835,-0.100923434,0.023289666,-0.070071384,-0.0502462,-0.07730379,0.09591206,-0.031040132,0.07270492,-0.05658043,-0.061820865,-0.029605927,-0.004654394,0.08467576,0.00082948024,0.08295158,0.057563566,0.10216287,0.11822895,0.03284174,-0.016164197,-0.01862578,-0.011990695,0.003888761,0.012149461,-0.025161821,0.042447723,-0.054758374,-0.037424233,0.05312201,-0.011896019,0.08507561,-0.09256,0.00041233352,0.038561802]	\N	\N
3	4	3	FastAPI protected endpoint returned 401 Unauthorized	Authorization header was missing the 'Bearer' prefix	Add the 'Bearer' prefix to the Authorization header (e.g., 'Authorization: Bearer <token>')	The user reported that after adding the prefix the endpoint returned HTTP 200 OK	verified	merged	f	f	\N	2026-12-15 21:59:07.82169+00	[-0.05658907,0.0833602,-0.059178684,-0.011999529,-0.04219224,-0.023289697,-0.036017857,-0.038858518,-0.032347724,-0.002814273,0.068265826,-0.085308135,0.010105489,0.018628813,0.078606665,-0.023301939,0.052495018,-0.028545314,0.03201678,-0.0005956015,-0.002412215,-0.010731571,-0.021175832,0.054796074,0.0038438651,-0.05738439,-0.060886454,0.03409111,0.015364775,0.07443747,0.014370889,-0.05884293,-0.10353018,-0.015630912,-0.026641548,0.08201746,0.033279333,-0.034302063,0.10756102,-0.037758853,0.041971143,-0.030472882,-0.04653102,-0.04299072,0.039642416,-0.020398377,0.030626493,0.010084737,-0.01153304,-0.011122384,0.018741446,0.018106462,-0.008140317,0.015769528,-0.09818948,0.0018241712,-0.058330733,0.08113884,0.037725337,0.05460743,-0.004851976,-0.1266757,0.092408426,-0.039018445,-0.025196975,-0.03246393,-0.065916136,-0.0811016,0.010487718,0.014976776,0.03608294,0.0478701,-0.12944272,0.026250897,0.057566594,0.037361033,-0.061351,0.021141943,0.016922275,-0.05268352,0.036133226,-0.05288761,0.0074791904,0.09310487,-0.020214204,0.01650626,-0.030419426,0.030621303,-0.02788403,-0.017059943,0.11391381,-0.03763924,-0.034195025,-0.043758415,0.04911444,-0.026863331,-0.056576308,-0.059453588,-0.08800355,-0.032197706,-0.011705859,-0.048775326,-0.03474192,0.00030361532,0.040743634,0.0018639688,0.06351188,0.0037659602,0.022753727,0.052241992,0.0048505557,0.010673413,-0.033986036,0.012683375,-0.07583739,0.10082567,-0.089784786,-0.0038900909,0.018939288,-0.003206675,-0.08407131,-0.016075347,0.0073999036,0.06267354,0.028355593,-0.03803641,0.037160557,3.689684e-34,-0.008136989,0.037014384,0.009077794,-0.03096227,0.014851385,-0.03525756,0.08051961,-0.03118274,-0.02264891,-0.007042854,-0.013308798,-0.012136768,0.0120952055,0.05697581,0.005408107,-0.042056765,0.013622607,0.010998827,0.012732039,0.026644817,-0.023166109,-0.028512826,0.08993489,-0.049875356,-0.03437685,0.08339131,0.041297194,0.016313313,0.04282004,0.03793476,-0.04793728,0.008858589,0.062445883,-0.058176257,0.07490932,-0.020053016,0.07177695,0.0056432937,-0.08139799,-0.014860091,-0.0011621811,-0.012986242,-0.045529045,-0.06021682,-0.06802877,-0.02849718,-0.07081793,0.08854399,0.11172931,0.035448074,-0.12454542,0.01604327,0.00045014516,-0.01943428,-0.027922379,-0.06376717,-0.00096556265,0.04671825,-0.04354929,-0.027245155,-0.022389973,0.048198037,-0.04671563,0.0014204872,-0.04384293,-0.013002053,-0.00020877724,0.043360513,0.010931404,0.087777205,0.050262544,0.04859238,0.052279897,0.007762415,-0.033309985,-0.024218362,0.047453288,0.10557176,0.08744797,0.0029096801,0.040243093,0.031467177,0.0039992044,0.034208793,-0.03154974,0.013022112,-0.0059672273,0.04427902,0.0032623694,-0.009310163,0.107084334,0.012784151,0.024367519,0.09726627,-0.10963307,-2.2138293e-33,0.021933075,-0.045592096,0.03265501,-0.056265604,0.04629155,0.01167732,-0.037942618,0.009512027,-0.04010156,0.07290009,0.08017643,0.014793524,-0.11203565,0.05364998,0.029922545,-0.043358084,-0.04401778,-0.037391875,0.045075588,-0.044573944,0.017573949,0.014232374,0.01928915,0.02325859,-0.00092185853,0.0029368657,-0.020550715,0.02154844,-0.06552175,-0.034841448,-0.009214644,-0.0004931971,-0.06860727,0.012433321,0.050984327,-0.05647933,-0.020157391,0.118275605,0.062464427,-0.0713993,0.07510388,-0.080591105,0.04301109,0.027594725,0.054454345,0.0033918219,-0.00017320592,-0.05063585,-0.041789997,0.044390727,0.038543094,0.017452061,0.07963458,0.021863425,0.031478003,-0.037656695,0.018184943,-0.07206106,-0.019803172,-0.08409195,-0.036067884,-0.09782483,-0.00034031912,0.13724706,0.053518265,0.013756971,-0.045337968,-0.09465702,-0.013207367,0.002979199,-0.0229841,-0.12625776,-0.028179213,0.044780407,0.046060435,-0.032977212,-0.051177517,-0.005948854,0.0702976,0.021943526,-0.074703224,-0.007941743,-0.06771079,-0.013137759,0.033982947,-0.06634156,-0.03888782,0.012232402,0.015799448,0.09083267,0.02673176,0.07414692,-0.01473475,0.016122041,0.076521955,-3.3592308e-08,0.028581355,0.022973288,-0.03176398,0.0703282,-0.025067976,0.05288645,-0.031412948,-0.03531917,-0.021758076,-0.008303615,-0.09451602,-0.063387096,-0.0076756827,-0.0076051652,-0.025934787,-0.06679392,-0.03348677,-0.0047293734,0.026090037,-0.100520186,-0.060764894,0.042470846,0.054775484,-0.12035352,-0.07305737,0.0755442,0.03604676,0.079463035,-0.063320845,-0.048593033,-0.07369221,-0.010556762,-0.082076974,-0.06486631,-0.08619,0.052310806,-0.0025875778,0.06389695,-0.0034020024,0.0037122408,-0.02392931,0.0645266,0.052340653,-0.029712461,0.0404584,0.06446608,0.07079624,0.11428962,0.08797501,-0.037743233,-0.036956828,-0.03434617,0.01698812,-0.009428621,-0.070103884,0.037318084,-0.049229782,-0.09874025,0.0031423613,-0.009842828,0.14197798,-0.012669078,0.004784021,0.08008568]	\N	\N
\.


--
-- Data for Name: chats; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.chats (id, title, parent_id, fork_id, created_at, archived_at) FROM stdin;
1	API Check	\N	\N	2026-12-15 17:00:29.821567+00	\N
2	Authentication Debugging	1	2	2026-12-15 17:04:31.415318+00	\N
3	API	\N	\N	2026-12-15 18:44:08.39074+00	\N
4	API-fork	3	12	2026-12-15 18:44:32.938464+00	\N
\.


--
-- Data for Name: messages; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.messages (id, chat_id, role, content) FROM stdin;
1	1	user	My Flask API is returning a 401 error.\n
2	1	assistant	DEMO: This is a simulated reply. Describe your problem, cause and tested fix in this branch.
3	2	user	Explain that adding the Bearer token fixed the issue.\n
4	2	assistant	DEMO: This is a simulated reply. Describe your problem, cause and tested fix in this branch.
5	2	user	My Flask API is returning a 401 error.\n
6	2	assistant	DEMO: This is a simulated reply. Describe your problem, cause and tested fix in this branch.
7	2	user	My Flask API is returning a 401 error.\n
8	2	assistant	A **401 Unauthorized** response from a Flask API usually indicates that the request did not provide the correct authentication credentials (or any at all).  \nBelow are the most common causes and quick‑check steps to resolve it, followed by a minimal “Bearer‑token” example that often fixes the issue when the API expects a JWT or other token‑based auth.\n\n---\n\n## 1. Check How Your API Is Configured to Authenticate\n\n| What to look for | Typical location | Why it matters |\n|-------------------|-------------------|----------------|\n| **Authentication decorator / guard** | `@login_required`, `@jwt_required`, `@auth.login_required`, etc. | Determines what credentials the endpoint expects. |\n| **Auth configuration** | `app.config['JWT_SECRET_KEY']`, `app.config['AUTH_TOKEN_HEADER']`, or a custom `AuthMiddleware` | Defines token format, header name, etc. |\n| **Flask‑Login** | `login_manager.init_app(app)` | Uses session cookies, not tokens. |\n| **Flask‑JWT / Flask‑JWT‑Extended** | `jwt.init_app(app)` | Looks for `Authorization: Bearer <jwt>` by default. |\n\n> **Tip**: If you’re using **Flask‑JWT‑Extended** (the most common library for JWT), it expects the token in the HTTP header `Authorization` with the value `Bearer <token>`.  \n> If you’re using **Flask‑Login**, it will look for a signed session cookie instead.\n\n---\n\n## 2. Verify the Request Sent to the API\n\n1. **Inspect Headers** – Make sure the request includes the right header.\n   ```http\n   GET /protected-route HTTP/1.1\n   Host: api.example.com\n   Authorization: Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1…\n   ```\n2. **Check the Token** – Is it a valid JWT, or a simple API key?  \n   • JWT: should contain `exp`, `iat`, etc.  \n   • API key: often just a string, but some frameworks still expect `Bearer` prefix.\n3. **Confirm Expiration** – Tokens that have expired will trigger a 401.\n\n---\n\n## 3. Common Fixes\n\n| Problem | Fix |\n|---------|-----|\n| **Missing Authorization header** | Add `Authorization: Bearer <token>` to the request. |\n| **Wrong header name** | Some custom auth setups expect `X-Auth-Token` or `Api-Key`. Check config. |\n| **Invalid/expired token** | Regenerate or refresh the token. |\n| **Token not in request** | If you’re using a client library (e.g., `requests`, `axios`), make sure you pass the header correctly. |\n| **Wrong secret/key** | If the server uses a secret that doesn’t match the one used to sign the JWT, you’ll get 401. |\n| **CSRF protection on a stateless API** | Disable CSRF or provide the token via header if you’re mixing session auth. |\n\n---\n\n## 4. Quick Example: Adding a Bearer Token (Python `requests`)\n\n```python\nimport requests\n\napi_url = "https://api.example.com/secure-data"\ntoken = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."\n\nheaders = {\n    "Authorization": f"Bearer {token}",\n    "Content-Type": "application/json"\n}\n\nresponse = requests.get(api_url, headers=headers)\n\nif response.status_code == 200:\n    print("Success!", response.json())\nelse:\n    print(f"Error {response.status_code}: {response.text}")\n```\n\n**Why this often fixes the 401**  \n- The `Authorization: Bearer` header is the standard way JWT libraries look for credentials.  \n- If your API is configured with `@jwt_required()` (Flask‑JWT‑Extended), it will immediately find the token and validate it.  \n- Without the header, the decorator returns `401 Unauthorized` before the route logic runs.\n\n---\n\n## 5. If You’re Still Seeing 401\n\n1. **Enable Debug Logging**  \n   ```python\n   import logging\n   logging.basicConfig(level=logging.DEBUG)\n   ```\n   Look at the Flask/JWT logs to see why auth failed.\n\n2. **Check Server‑Side Errors**  \n   In development, Flask will usually return a detailed message. In production, it might just be “401”. Use `app.debug = True` or `app.config['DEBUG'] = True` temporarily to get more insight.\n\n3. **Compare Client vs Server**  \n   - Use a tool like **Postman** or **curl** to manually send a request with the token.  \n   - Verify the response headers; sometimes the server sends `WWW-Authenticate: Bearer realm="api"`.\n\n4. **Cross‑Check Clock Skew**  \n   JWT validation can fail if the server’s clock is off by more than a few minutes. Ensure NTP sync.\n\n5. **Review Token Generation**  \n   - Make sure the token’s audience (`aud`) and issuer (`iss`) match what the server expects.  \n   - If the server checks `sub` or custom claims, ensure they’re present.\n\n---\n\n## 6. Summary\n\nA 401 error means “unauthenticated.”  \nAdding the correct **Bearer token** to the `Authorization` header is often the simplest and most effective fix, especially when your Flask API uses JWT or token‑based auth.  \n\nIf the token is already present but you still get a 401, double‑check:\n\n1. The header name and format.\n2. Token validity (signature, expiration, claims).\n3. Server‑side auth configuration.\n\nOnce the token is accepted, the endpoint should return `200 OK` (or whatever status your logic dictates).
9	1	user	My Flask API is returning a 401 error.\n
10	1	assistant	**A quick “cheat‑sheet” for 401 Unauthorized errors in a Flask API**\n\n| Typical cause | What to check | Quick fix |\n|---------------|---------------|-----------|\n| **Missing `Authorization` header** | Does the client send a header? | Add the header (e.g. `Authorization: Bearer <jwt>`). |\n| **Wrong token / expired JWT** | Verify the token’s signature and expiry. | Re‑issue the token or update the server’s secret/key. |\n| **Incorrect authentication decorator** | `@login_required` (Flask‑Login) or `@jwt_required()` (Flask‑JWT‑Extended) may be on the wrong route or mis‑configured. | Remove or move the decorator, or adjust its arguments. |\n| **CSRF token missing for `POST`/`PUT`** | When using Flask‑WTF or `@csrf.exempt`. | Add the CSRF token or exempt the route if you’re building a pure API. |\n| **Wrong `app.config['JWT_SECRET_KEY']` / `app.config['SECRET_KEY']`** | The key used to sign the token doesn’t match the key used to verify it. | Ensure the same key is used everywhere. |\n| **Route is protected but no authentication middleware is installed** | The route uses `@login_required`, but you forgot to init `LoginManager`. | `login_manager.init_app(app)` (Flask‑Login) or `jwt.init_app(app)` (Flask‑JWT‑Extended). |\n| **Mismatched host / CORS policy** | The client’s origin isn’t allowed; a 401 may be returned by a proxy. | Add CORS headers: `CORS(app)` or configure allowed origins. |\n\n---\n\n## 1. Verify the client request\n\n```bash\ncurl -i \\\n  -H "Content-Type: application/json" \\\n  -H "Authorization: Bearer <token>" \\\n  http://localhost:5000/api/secret\n```\n\nCheck the response headers and body:\n\n```text\nHTTP/1.0 401 UNAUTHORIZED\nContent-Type: application/json; charset=utf-8\nX-Error-Message: Unauthorized\n```\n\nIf the `Authorization` header is missing or malformed, Flask will hit the 401 path.\n\n---\n\n## 2. Inspect the Flask side\n\n### a. Route definition\n\n```python\nfrom flask import Flask, request, jsonify\nfrom flask_jwt_extended import (\n    JWTManager, jwt_required, get_jwt_identity\n)\n\napp = Flask(__name__)\napp.config["JWT_SECRET_KEY"] = "super-secret"   # <-- must match the one that signed the JWT\njwt = JWTManager(app)\n\n@app.route("/api/secret")\n@jwt_required()\ndef secret():\n    current_user = get_jwt_identity()\n    return jsonify({"msg": f"Hello, {current_user}!"})\n```\n\n* Make sure the decorator matches the auth scheme you’re using.  \n* If you’re using Flask‑Login, the decorator is `@login_required` and you need a `login_manager` object.\n\n### b. Token verification\n\n```python\nfrom flask import request, abort\nfrom jose import jwt, JWTError\n\ndef verify_token():\n    auth_header = request.headers.get("Authorization", None)\n    if not auth_header or not auth_header.startswith("Bearer "):\n        abort(401, description="Missing or malformed Authorization header")\n\n    token = auth_header.split(" ")[1]\n    try:\n        payload = jwt.decode(\n            token,\n            app.config["JWT_SECRET_KEY"],\n            algorithms=["HS256"],\n        )\n        return payload\n    except JWTError as exc:\n        abort(401, description=str(exc))\n```\n\nIf the JWT is expired or the signature is wrong, `jwt.decode` throws an exception → 401.\n\n---\n\n## 3. Common pitfalls & debugging tips\n\n| Pitfall | Why it happens | How to spot it | Quick fix |\n|---------|----------------|----------------|-----------|\n| **Token created with a different secret** | The secret used to sign the token differs from the one used to verify it. | `jwt.decode` will throw `InvalidSignatureError`. | Use the same secret in both places. |\n| **Using `Flask-Login` with a JWT** | `@login_required` expects a user session, not a JWT. | The request will be rejected before hitting your logic. | Either switch to `@jwt_required` or load the user from the session. |\n| **CSRF for API calls** | CSRF protection is on, but the API is stateless. | Flask‑WTF’s CSRF will raise a 401 if the token is missing. | Disable CSRF for API routes (`@csrf.exempt`) or send the CSRF token. |\n| **CORS pre‑flight returning 401** | The OPTIONS pre‑flight request is blocked. | `curl -i -X OPTIONS http://...` returns 401. | Add `CORS(app, resources={r"/api/*": {"origins": "*"}})` or set appropriate headers. |\n| **Wrong `request.authorization` usage** | Using `request.authorization` with Basic Auth but sending JWT instead. | `request.authorization` will be `None`. | Use `request.headers.get("Authorization")` directly. |\n| **Misconfigured Flask‑JWT‑Extended** | `jwt_required()` is called but the app isn’t configured (`JWT_SECRET_KEY`). | The decorator aborts with 401. | Add `app.config["JWT_SECRET_KEY"]` and `jwt.init_app(app)`. |\n\n---\n\n## 4. Minimal reproducible test\n\n```python\n# app.py\nfrom flask import Flask, jsonify\nfrom flask_jwt_extended import JWTManager, jwt_required, create_access_token\n\napp = Flask(__name__)\napp.config["JWT_SECRET_KEY"] = "dev-secret"\njwt = JWTManager(app)\n\n@app.route("/login", methods=["POST"])\ndef login():\n    # In real life you’d verify username/password here\n    access_token = create_access_token(identity="alice")\n    return jsonify(access_token=access_token)\n\n@app.route("/secret")\n@jwt_required()\ndef secret():\n    return jsonify({"msg": "You have access!"})\n```\n\n```bash\n# 1. Start the server\n$ python app.py\n\n# 2. Get a token\n$ curl -X POST http://127.0.0.1:5000/login\n# {"access_token":"<jwt>"}\n\n# 3. Call the protected route\n$ curl -H "Authorization: Bearer <jwt>" http://127.0.0.1:5000/secret\n# {"msg":"You have access!"}\n```\n\nIf step 3 returns 401, double‑check:\n\n* The header name (`Authorization`) and value (`Bearer <token>`) exactly match.\n* The token is the same one issued in step 2.\n* `JWT_SECRET_KEY` in the server matches the signing key.\n\n---\n\n## 5. When the client is a browser (CORS + 401)\n\nBrowsers will automatically add an **OPTIONS** pre‑flight request. If your API returns 401 to the OPTIONS request, the real request never happens.\n\n```python\n# Add this before any routes\n@app.after_request\ndef add_cors_headers(resp):\n    resp.headers["Access-Control-Allow-Origin"] = "*"\n    resp.headers["Access-Control-Allow-Headers"] = "Authorization,Content-Type"\n    resp.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"\n    return resp\n```\n\nAlternatively, use Flask‑CORS:\n\n```bash\npip install flask-cors\n```\n\n```python\nfrom flask_cors import CORS\nCORS(app, resources={r"/api/*": {"origins": "*"}})\n```\n\n---\n\n## 6. Summary checklist\n\n1. **Is the `Authorization` header present?**  \n2. **Is the token valid?** – signature, algorithm, expiry.  \n3. **Does the route use the right decorator?** (`@jwt_required`, `@login_required`, etc.)  \n4. **Are the secret keys consistent?**  \n5. **Is CSRF protection interfering?**  \n6. **Does CORS allow the origin?**  \n7. **Check Flask logs** for `401 Unauthorized` with stack trace – it often points to the exact line raising the error.\n\n---\n\n### Next steps\n\n* If you can share a minimal snippet of the route and the authentication code, we can pinpoint the exact line causing the 401.  \n* If you’re using a specific extension (Flask‑Login, Flask‑JWT‑Extended, Flask‑OAuthlib, etc.), let us know so we can tailor the advice.\n\nHappy debugging! 🚀
11	3	user	I am building a FastAPI backend with JWT authentication, but my protected endpoint returns a 401 Unauthorized error.
12	3	assistant	Here’s a quick “cheat‑sheet” for the most common reasons a FastAPI route that uses a JWT‑based dependency will return **401 Unauthorized**.  \nPick the items that match what you’re doing and you’ll usually see the problem right away.\n\n---\n\n## 1.  The `Authorization` header is wrong / missing\n| What to check | Why it matters |\n|----------------|----------------|\n| Header key | Must be `Authorization` (case‑sensitive). |\n| Prefix | Must be `Bearer` (exact spelling + space). |\n| Value | The token must be the exact JWT string you generated. |\n\n**Example** – correct header in a curl/HTTPie request:\n\n```bash\ncurl -H "Authorization: Bearer eyJhbGciOi..." http://localhost:8000/protected\n```\n\nIf you send `Token`, `Basic`, or forget the header entirely, FastAPI will immediately raise a 401.\n\n---\n\n## 2.  The JWT is malformed / expired / signed with a different key\n| Problem | Symptoms | Fix |\n|---------|----------|-----|\n| Wrong `alg` in the header | `jwt.exceptions.InvalidAlgorithmError` or silent decode error | Encode & decode with the **same algorithm** (`HS256`, `RS256`, …). |\n| Different secret | `InvalidSignatureError` | Use the *exact* secret/keys that were used to sign the token. |\n| Expired token (`exp` claim) | `jwt.exceptions.ExpiredSignatureError` | Generate a fresh token, or adjust `exp`. |\n\nIf you’re using `python-jose`:\n\n```python\nfrom jose import jwt, JWTError\n\ntry:\n    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])\nexcept JWTError:\n    raise credentials_exception  # 401\n```\n\n---\n\n## 3.  The dependency function (`get_current_user`) is throwing\nFastAPI will return 401 whenever a dependency raises an `HTTPException` with `status_code=401`.  \nCommon pitfalls:\n\n| Issue | Why it happens | Quick fix |\n|-------|----------------|-----------|\n| `jwt.decode` throws → you forgot to catch it or raise your own 401 | Token invalid | Wrap in `try/except JWTError` and raise the same `credentials_exception`. |\n| `payload.get("sub")` returns `None` | Token missing `sub` claim | Add a check and raise `credentials_exception`. |\n| User not found in DB | Wrong user id / lookup fails | Verify DB query and return a user or raise 401. |\n| Function signature doesn’t include the dependency | Route never runs dependency, so FastAPI falls back to default 401 for missing auth | Add `current_user: User = Depends(get_current_user)` to your route function signature. |\n\n---\n\n## 4.  The route decorator uses `dependencies=[Depends(...)]` instead of a function parameter\n| What happens | Why it’s a problem | What to do |\n|--------------|-------------------|------------|\n| `@app.get("/protected", dependencies=[Depends(get_current_user)])` | The dependency runs, but its return value isn’t passed to the route. If the dependency raises 401, the route still returns 401, even if you didn’t intend to require authentication. | Use a parameter: `async def protected(current_user: User = Depends(get_current_user))`. |\n\n---\n\n## 5.  Using a custom `HTTPBearer` or `OAuth2PasswordBearer` that expects a different scheme\nIf you defined a custom `HTTPBearer`:\n\n```python\nbearer_scheme = HTTPBearer(auto_error=False)\n```\n\nand you forget to set `auto_error=True`, you’ll get a *None* token and a 401.  \nMake sure your `auto_error` setting matches your intended behavior.\n\n---\n\n## 6.  Debugging checklist\n\n1. **Print the raw header** inside the dependency to see exactly what the client sent.\n\n   ```python\n   async def get_current_user(request: Request):\n       auth = request.headers.get("Authorization")\n       print("Auth header:", auth)\n   ```\n\n2. **Add logging** around the `jwt.decode` call.\n\n   ```python\n   try:\n       payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])\n       print("payload:", payload)\n   except JWTError as exc:\n       print("decode error:", exc)\n       raise credentials_exception\n   ```\n\n3. **Verify the token manually** with an online JWT debugger (e.g., jwt.io) to confirm the payload and signature.\n\n4. **Test with FastAPI’s TestClient** to ensure your test harness sends the header correctly.\n\n   ```python\n   from fastapi.testclient import TestClient\n\n   client = TestClient(app)\n   response = client.get("/protected", headers={"Authorization": f"Bearer {token}"})\n   ```\n\n---\n\n## 7.  Minimal working example\n\n```python\n# main.py\nfrom fastapi import FastAPI, Depends, HTTPException, status, Request\nfrom fastapi.security import OAuth2PasswordBearer\nfrom jose import jwt, JWTError\n\napp = FastAPI()\noauth2_scheme
13	4	user	I discovered that the Authorization header was missing the Bearer prefix. After correcting it, the protected endpoint returned HTTP 200 OK.
14	4	assistant	Great! Adding the `Bearer` prefix is the most common culprit. Since you’re now getting a **200 OK**, it means the dependency is successfully decoding the JWT and your protected route is executing as expected.\n\n---\n\n## 🎉 Quick “next‑step” checklist\n\n| What to do | Why it matters |\n|------------|----------------|\n| **Store the token securely on the client** | Avoid XSS/CSRF. Prefer `httpOnly` cookies or secure local storage + same‑site policy. |\n| **Set a short expiry (`exp`)** | Tokens that live too long can be misused if leaked. |\n| **Refresh tokens** | For long‑lived sessions, implement a refresh‑token flow (e.g., `/refresh` endpoint). |\n| **Validate `iss`, `aud`** | If you’re issuing tokens that are only valid for your own app, check issuer and audience claims. |\n| **Add role/permission checks** | `payload.get("role")` → guard routes with `Depends(role_required("admin"))`. |\n| **Rate‑limit / monitor auth failures** | Helps detect brute‑force or abuse. |\n| **Use HTTPS** | JWTs are just base64; without TLS they can be intercepted. |\n\n---\n\n## 📦 Sample “full” auth flow (FastAPI + OAuth2PasswordBearer)\n\nBelow is a minimal, ready‑to‑copy snippet that shows the entire flow—from login to protected route—so you can compare it to your own code.\n\n```python\nfrom datetime import datetime, timedelta\nfrom typing import Optional\n\nfrom fastapi import FastAPI, Depends, HTTPException, status, Request\nfrom fastapi.security import OAuth2PasswordBearer\nfrom jose import JWTError, jwt\n\n# ---------- Config ----------\nSECRET_KEY = "YOUR_SECRET_KEY"\nALGORITHM = "HS256"\nACCESS_TOKEN_EXPIRE_MINUTES = 30\n\napp = FastAPI()\noauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")\n\n# ---------- Mock DB ----------\nfake_users_db = {\n    "alice": {"username": "alice", "password": "wonderland", "full_name": "Alice Liddell", "disabled": False},\n    # add more users as needed\n}\n\n# ---------- Utility ----------\ndef create_access_token(data: dict, expires_delta: Optional[timedelta] = None):\n    to_encode = data.copy()\n    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))\n    to_encode.update({"exp": expire, "sub": data["sub"]})\n    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)\n\n# ---------- Auth dependencies ----------\nasync def get_current_user(token: str = Depends(oauth2_scheme)):\n    credentials_exception = HTTPException(\n        status_code=status.HTTP_401_UNAUTHORIZED,\n        detail="Could not validate credentials",\n        headers={"WWW-Authenticate": "Bearer"},\n    )\n    try:\n        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])\n        username: str = payload.get("sub")\n        if username is None:\n            raise credentials_exception\n    except JWTError:\n        raise credentials_exception\n\n    user_dict = fake_users_db.get(username)\n    if user_dict is None:\n        raise credentials_exception\n    return user_dict\n\n# ---------- Endpoints ----------\n@app.post("/token")\nasync def login(form_data: Request):\n    # In real life: use OAuth2PasswordRequestForm\n    data = await form_data.json()\n    username = data.get("username")\n    password = data.get("password")\n\n    user = fake_users_db.get(username)\n    if not user or user["password"] != password:\n        raise HTTPException(status_code=400, detail="Incorrect username or password")\n\n    access_token = create_access_token(data={"sub": username})\n    return {"access_token": access_token, "token_type": "bearer"}\n\n@app.get("/protected")\nasync def protected_route(current_user: dict = Depends(get_current_user)):\n    return {"message": f"Hello {current_user['full_name']}!"}\n```\n\n### How it works\n1. **`/token`** – Accepts `username`/`password`, verifies credentials, returns a signed JWT.\n2. **`OAuth2PasswordBearer`** – Extracts the `Authorization: Bearer <token>` header automatically.\n3. **`get_current_user`** – Decodes the token, checks claims, loads the user from the “DB”, and raises **401** on any failure.\n4. **`/protected`** – Requires a valid token; if everything checks out, the user info is injected into the path operation.\n\n---\n\n## 🚀 Tips for production\n\n| Tip | Why |\n|-----|-----|\n| **Move secret to environment** | Avoid hard‑coding keys in source. |\n| **Rotate secrets** | Change keys and re‑issue tokens if you suspect compromise. |\n| **Use HTTPS everywhere** | JWTs are just strings; TLS protects them in transit. |\n| **Add CORS properly** | Prevent cross‑origin requests that could leak tokens. |\n| **Log auth events** | Keep audit trail for failed logins / token usage. |\n\n---\n\n### Still seeing issues?\n\n- Double‑check that the token you receive from `/token` matches the one you’re sending to `/protected`.\n- Ensure the client (browser, Postman, curl, etc.) is preserving the header exactly (`Authorization: Bearer <token>`).\n- Verify that the time on your server and client are in sync; a large clock drift can make a fresh token look expired.\n\nIf anything else crops up, feel free to share the error message or code snippet—happy to help debug further!
15	3	user	What caused our JWT authentication error, and how did we resolve it in the branch?
16	3	assistant	I’m not seeing a repository attached to this conversation, so I don’t have the exact code or commit history to pinpoint the exact cause of the 401 Unauthorized error or the fix that was applied in your branch.\n\nIf you can share:\n\n1. **The relevant branch name or commit hash** (so I can locate the exact change).  \n2. **The `get_current_user` dependency** and how you generate/verify the JWT.  \n3. **The protected route signature** (the parameters it expects).  \n4. **Any error logs or stack traces** that appeared when the 401 was returned.\n\nWith that information I can look through the code, identify the mismatch (e.g., wrong header prefix, expired token, algorithm mismatch, missing dependency injection, etc.), and explain exactly how the branch fixed the issue.
17	3	user	What caused our JWT authentication error, and how did we resolve it in the branch?
18	3	assistant	**What caused the error**\n\nThe protected endpoint was returning **401 Unauthorized** because the client was sending the JWT without the required `Bearer` prefix in the `Authorization` header.  \nFastAPI’s authentication middleware (e.g., `OAuth2PasswordBearer` or a custom dependency that expects a `Bearer` token) checks that the header begins with `"Bearer "`; if it doesn’t, the token is considered missing and a 401 is thrown.\n\n*Artifact reference: `id=2` – “Missing Bearer prefix in Authorization header”*  \n\n**How we fixed it**\n\nIn the branch that was merged, we updated the client (or the test harness) to prepend the word `Bearer` followed by a space to the JWT:\n\n```http\nAuthorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...\n```\n\nAfter this change the token was accepted, the dependency decoded it successfully, and the protected endpoint returned **200 OK**.\n\n*Artifact reference: `id=2` – “Add Bearer prefix to Authorization header” – verified and merged.*
19	3	user	What is Binary search in c++\n
20	3	assistant	## Binary Search in C++ – What It Is\n\nBinary search is a classic algorithm for **finding the position of a target value** in a **sorted** array (or any random‑access container) in **logarithmic time**.\n\n| Property | Description |\n|----------|-------------|\n| **Input** | Sorted sequence (vector, array, etc.) of `n` elements. |\n| **Output** | Index of the target value if found, or a sentinel (e.g., `-1` or `std::optional<size_t>`) indicating “not found”. |\n| **Complexity** | `O(log n)` comparisons. |\n| **Space** | `O(1)` auxiliary space for iterative form, `O(log n)` recursion stack if implemented recursively. |\n\n---\n\n## How It Works (Iterative Version)\n\n1. **Set** two pointers: `left = 0`, `right = n‑1`.  \n2. **While** `left <= right`:\n   * `mid = left + (right - left) / 2`  (avoid overflow).\n   * **If** `arr[mid] == target` → return `mid`.\n   * **If** `arr[mid] < target` → search the right half: `left = mid + 1`.\n   * **Else** → search the left half: `right = mid - 1`.\n3. **Return** “not found” if the loop ends.\n\n---\n\n## C++ Implementation\n\n```cpp\n#include <vector>\n#include <optional>\n#include <iostream>\n\n// Iterative binary search\ntemplate <typename T>\nstd::optional<size_t> binary_search(const std::vector<T>& arr, const T& target)\n{\n    size_t left = 0;\n    size_t right = arr.size();          // one past the last valid index\n    while (left < right)\n    {\n        size_t mid = left + (right - left) / 2;\n        if (arr[mid] == target)\n            return mid;                 // found\n\n        if (arr[mid] < target)\n            left = mid + 1;             // target is in the right half\n        else\n            right = mid;                // target is in the left half\n    }\n    return std::nullopt;                // not found\n}\n```\n\n### Example\n\n```cpp\nint main()\n{\n    std::vector<int> data = {1, 3, 5, 7, 9, 11};\n    auto idx = binary_search(data, 7);\n\n    if (idx)\n        std::cout << "Found at index " << *idx << '\\n';\n    else\n        std::cout << "Not found\\n";\n}\n```\n\nOutput:\n\n```\nFound at index 3\n```\n\n---\n\n## Recursively\n\n```cpp\ntemplate <typename T>\nstd::optional<size_t> binary_search_rec(\n    const std::vector<T>& arr, const T& target,\n    size_t left, size_t right)\n{\n    if (left > right) return std::nullopt;\n    size_t mid = left + (right - left) / 2;\n\n    if (arr[mid] == target) return mid;\n    if (arr[mid] < target)\n        return binary_search_rec(arr, target, mid + 1, right);\n    return binary_search_rec(arr, target, left, mid - 1);\n}\n```\n\nCall it as `binary_search_rec(arr, target, 0, arr.size() - 1);`.\n\n---\n\n## Key Takeaways\n\n| Topic | Note |\n|-------|------|\n| **Precondition** | The container must be sorted in the order you are searching for. |\n| **Result** | The index of the first occurrence (if duplicates) – if you need a specific one, add a tie‑break. |\n| **Libraries** | The C++ Standard Library already provides a ready‑made version: `std::lower_bound`, `std::upper_bound`, and `std::binary_search` (the latter only tells existence). |\n| **Safety** | Use `size_t` and `mid = left + (right - left) / 2` to prevent overflow. |\n\nBinary search is the backbone of many higher‑level algorithms (e.g., searching in sorted sets, performing binary search on answer ranges) and is a staple skill for any C++ developer.
\.


--
-- Name: artifacts_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.artifacts_id_seq', 4, true);


--
-- Name: chats_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.chats_id_seq', 9, true);


--
-- Name: messages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.messages_id_seq', 21, true);


--
-- Name: artifacts artifacts_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.artifacts
    ADD CONSTRAINT artifacts_pkey PRIMARY KEY (id);


--
-- Name: chats chats_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.chats
    ADD CONSTRAINT chats_pkey PRIMARY KEY (id);


--
-- Name: messages messages_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (id);


--
-- Name: artifacts_branch_idx; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX artifacts_branch_idx ON public.artifacts USING btree (branch_id);


--
-- Name: artifacts_parent; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX artifacts_parent ON public.artifacts USING btree (parent_id, status);


--
-- Name: chats_parent_idx; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX chats_parent_idx ON public.chats USING btree (parent_id);


--
-- Name: messages_chat; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX messages_chat ON public.messages USING btree (chat_id, id);


--
-- Name: artifacts artifacts_branch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.artifacts
    ADD CONSTRAINT artifacts_branch_id_fkey FOREIGN KEY (branch_id) REFERENCES public.chats(id);


--
-- Name: artifacts artifacts_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.artifacts
    ADD CONSTRAINT artifacts_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.chats(id);


--
-- Name: chats chats_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.chats
    ADD CONSTRAINT chats_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.chats(id);


--
-- Name: messages messages_chat_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_chat_id_fkey FOREIGN KEY (chat_id) REFERENCES public.chats(id);


--
-- PostgreSQL database dump complete
--

\unrestrict mHChpxJBmX4wchGZH6Kpaa6p7Q5ID4F8yFkkDGuJWg5PHYEYAHl6zgXS48WogBR


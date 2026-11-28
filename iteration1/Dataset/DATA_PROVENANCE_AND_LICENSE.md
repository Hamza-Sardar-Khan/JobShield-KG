# Data provenance and licenses

**O*NET 31.0** (https://www.onetcenter.org/database.html) is distributed under CC BY 4.0; attribution: U.S. Department of Labor / Employment and Training Administration and National Center for O*NET Development. Each task row retains its O*NET OnLine task listing URL. Extraction is an 11-occupation selected subset, not the official downloadable complete raw database. For a larger subset, download official data from the O*NET site and validate task identifiers and category ratings.

**Fields with original source grounding:** `soc_code`, occupation title, O*NET task text. Task IDs generated here (code-NN) are local identifiers, not official Task IDs.

**Team-created fields and relations:** selected core flags beyond cases checked on the O*NET detail page; `task_skills` and `curated_role_skill_map.csv`; task -> AI category; category -> aiOverlap; related occupation links. These are useful classroom hypotheses, not O*NET, ESCO, Anthropic or OpenAI factual classifications. The sample is not representative and should not support employment-risk recommendations without expert calibration.

**Source material:** `onet_occupation_extract.csv` and `onet_task_extract_and_annotations.csv` reproduce a short cited subset of original task text with direct source links. The full original O*NET 31.0 files are *not* included. If your instructor interprets “original dataset” strictly as official unmodified CSVs, download and include them separately from https://www.onetcenter.org/database.html.

Other proposed sources (ESCO, Anthropic Economic Index, GPTs-are-GPTs) are listed for future iteration but their data are not integrated in this demo. No claims from them are used to compute the current overlap percentages.

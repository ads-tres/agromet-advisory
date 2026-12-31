# Messages to check

Drafts in Amharic and Afaan Oromo, for a fluent speaker to check. No message goes to a real farmer until its words are checked and its advice is approved.

**How to check**

1. Read the whole messages first. Would a farmer in the zone understand them the first time?
2. Then go through the pieces. If one is right, write "OK" in the last column. If not, write the better wording there.
3. Keep the words in curly brackets, such as `{days}`, exactly as they are. The program fills them in.
4. Keep it short. A whole Afaan Oromo message must fit in one SMS, and an Amharic one in two.
5. Add your name and the date at the bottom.

The corrections then go into the admin, under Advisories, Message texts. This page is made by `python manage.py export_translations --output ../docs/translations.md`.

## Amharic

### Whole messages

1. አድዓ፦ ከሰኞ እስከ ዓርብ ከባድ ዝናብ ይጠበቃል (የመዝነብ ዕድሉ በጣም ከፍተኛ)። የውሃ መውረጃ ቦዮችን ያጽዱ፤ ይጠግኑ። -ሚቲዎሮሎጂ
2. አድዓ፦ የክረምት ዝናብ ከሰኞ እስከ ዓርብ ባሉት ቀናት ይጀምራል (የመዝነብ ዕድሉ ከፍተኛ)። ማሳ አዘጋጅተው በወቅቱ ይዝሩ። -ሚቲዎሮሎጂ
3. አድዓ፦ ከሰኞ እስከ ዓርብ ዝናብ ይኖራል፤ ከዚያ ግን ደረቅ ቀናት ይከተላሉ (የመዝነብ ዕድሉ መካከለኛ)። ማሳ ያዘጋጁ፤ ለመዝራት ግን ይጠብቁ። -ሚቲዎሮሎጂ
4. አድዓ፦ ከሰኞ እስከ ዓርብ ዝናብ አይጠበቅም (ደረቅ የመሆን ዕድሉ ከፍተኛ)። ውሃንና የአፈር እርጥበትን በቁጠባ ይጠቀሙ። -ሚቲዎሮሎጂ
5. አድዓ፦ ከሰኞ እስከ ዓርብ ዝናብ አይኖርም (ደረቅ የመሆን ዕድሉ ከፍተኛ)። የደረሰ ሰብልን በወቅቱ ሰብስበው ያከማቹ። -ሚቲዎሮሎጂ
6. አድዓ፦ በዚህ ሳምንት ብዙ ዝናብ አይጠበቅም (ደረቅ የመሆን ዕድሉ በጣም ከፍተኛ)። ውሃን በቁጠባ ይጠቀሙ። -ሚቲዎሮሎጂ
7. አድዓ፦ በዚህ ሳምንት ማክሰኞ፣ ረቡዕ እና ዓርብ ዝናብ ይጠበቃል (የመዝነብ ዕድሉ ከፍተኛ)። የዝናብ ውሃ ያጠራቅሙ። -ሚቲዎሮሎጂ
8. አድዓ፦ በዚህ ሳምንት 3 ቀናት ዝናብ ይጠበቃል (የመዝነብ ዕድሉ ከፍተኛ)። ማሳ ላይ የተኛ ውሃን ያስወግዱ። -ሚቲዎሮሎጂ

The first one as a voice call:

> ጤና ይስጥልኝ። ይህ ለአድዓ ወረዳ አርሶ አደሮች የተላከ የአየር ሁኔታ መልእክት ነው። ከሰኞ ሰኔ 15 እስከ ዓርብ ሰኔ 19 ከባድ ዝናብ ይጠበቃል፤ የመዝነብ ዕድሉ በጣም ከፍተኛ ነው። የውሃ መውረጃ ቦዮችን ያጽዱ፤ ይጠግኑ። መረጃው የኢትዮጵያ ሚቲዎሮሎጂ ኢንስቲትዩት ነው። እናመሰግናለን።

### Statements

| English meaning | Draft | Status | OK, or better wording |
| --- | --- | --- | --- |
| no rain is expected {days} | {days} ዝናብ አይጠበቅም | Draft |  |
| it stays dry {days} | {days} ዝናብ አይኖርም | Draft |  |
| heavy rain is expected on {days} | {days} ከባድ ዝናብ ይጠበቃል | Draft |  |
| not much rain is expected this week | በዚህ ሳምንት ብዙ ዝናብ አይጠበቅም | Draft |  |
| this week rain is expected on {days} | በዚህ ሳምንት {days} ዝናብ ይጠበቃል | Draft |  |
| this week rain is expected on {count} days | በዚህ ሳምንት {count} ቀናት ዝናብ ይጠበቃል | Draft |  |
| the {season} rains start on {days} | የ{season} ዝናብ {days} ባሉት ቀናት ይጀምራል | Draft |  |
| it rains on {days}, but dry days follow | {days} ዝናብ ይኖራል፤ ከዚያ ግን ደረቅ ቀናት ይከተላሉ | Draft |  |

### Actions

| English meaning | Draft | Status | OK, or better wording |
| --- | --- | --- | --- |
| Use water and soil moisture sparingly. | ውሃንና የአፈር እርጥበትን በቁጠባ ይጠቀሙ። | Draft |  |
| Harvest and store ripe crops on time. | የደረሰ ሰብልን በወቅቱ ሰብስበው ያከማቹ። | Draft |  |
| Clean and repair the drainage channels. | የውሃ መውረጃ ቦዮችን ያጽዱ፤ ይጠግኑ። | Draft |  |
| Use water sparingly. | ውሃን በቁጠባ ይጠቀሙ። | Draft |  |
| Collect and store rainwater. | የዝናብ ውሃ ያጠራቅሙ። | Draft |  |
| Drain standing water from the fields. | ማሳ ላይ የተኛ ውሃን ያስወግዱ። | Draft |  |
| Prepare the land and sow on time. | ማሳ አዘጋጅተው በወቅቱ ይዝሩ። | Draft |  |
| Prepare the land, and wait with sowing. | ማሳ ያዘጋጁ፤ ለመዝራት ግን ይጠብቁ። | Draft |  |

### Words

| English meaning | Draft | Status | OK, or better wording |
| --- | --- | --- | --- |
| the chance of dry weather is high | ደረቅ የመሆን ዕድሉ ከፍተኛ | Draft |  |
| the chance of dry weather is medium | ደረቅ የመሆን ዕድሉ መካከለኛ | Draft |  |
| the chance of dry weather is very high | ደረቅ የመሆን ዕድሉ በጣም ከፍተኛ | Draft |  |
| the chance of rain is high | የመዝነብ ዕድሉ ከፍተኛ | Draft |  |
| the chance of rain is medium | የመዝነብ ዕድሉ መካከለኛ | Draft |  |
| the chance of rain is very high | የመዝነብ ዕድሉ በጣም ከፍተኛ | Draft |  |
| Only a test | ለሙከራ ብቻ | Draft |  |
| Meteorology (as the sender) | ሚቲዎሮሎጂ | Draft |  |
| This is a test. It is not an official forecast. | ይህ ለሙከራ የተዘጋጀ ነው፤ ይፋዊ ትንበያ አይደለም። | Draft |  |
| This information is from the Ethiopian Meteorological Institute. | መረጃው የኢትዮጵያ ሚቲዎሮሎጂ ኢንስቲትዩት ነው። | Draft |  |

### Frames

| English meaning | Draft | Status | OK, or better wording |
| --- | --- | --- | --- |
| {source} Thank you for listening. | {source} ስላዳመጣችሁ እናመሰግናለን። | Draft |  |
| {woreda}: {statement}, {confidence}. {action} | {woreda}፦ {statement}፤ {confidence} ነው። {action} | Draft |  |
| Greetings to the farmers of {zone} zone. Here is this week's weather. | እንደምን ሰነበታችሁ የ{zone} ዞን አርሶ አደሮች። የዚህ ሳምንት የአየር ሁኔታ እንደሚከተለው ነው። | Draft |  |
| {woreda}: {statement} ({confidence}). {action} -{source} | {woreda}፦ {statement} ({confidence})። {action} -{source} | Draft |  |
| Hello. This is a weather message for the farmers of {woreda} woreda. {statement}, {confidence}. {action} {source} Thank you. | ጤና ይስጥልኝ። ይህ ለ{woreda} ወረዳ አርሶ አደሮች የተላከ የአየር ሁኔታ መልእክት ነው። {statement}፤ {confidence} ነው። {action} {source} እናመሰግናለን። | Draft |  |

### Names

| English | Draft | OK, or better wording |
| --- | --- | --- |
| Ada'a | አድዓ |  |
| Adama | አዳማ |  |
| Adama Town | አዳማ ከተማ |  |
| Adami Tulu Jido Kombolcha | አዳሚ ቱሉ ጂዶ ኮምቦልቻ |  |
| Batu Town | ባቱ ከተማ |  |
| Bishoftu Town | ቢሾፍቱ ከተማ |  |
| Bora | ቦራ |  |
| Boset | ቦሰት |  |
| Dugda | ዱግዳ |  |
| Fentale | ፈንታሌ |  |
| Gimbichu | ግምቢቹ |  |
| Liben Chukala | ሊበን ጩቃላ |  |
| Lume | ሉሜ |  |
| Belg | በልግ |  |
| Kiremt | ክረምት |  |
| Bega | በጋ |  |
| Barley | ገብስ |  |
| Chickpea | ሽምብራ |  |
| Haricot bean | ቦሎቄ |  |
| Maize | በቆሎ |  |
| Teff | ጤፍ |  |
| Wheat | ስንዴ |  |
| Monday | ሰኞ |  |
| Tuesday | ማክሰኞ |  |
| Wednesday | ረቡዕ |  |
| Thursday | ሐሙስ |  |
| Friday | ዓርብ |  |
| Saturday | ቅዳሜ |  |
| Sunday | እሑድ |  |
| Month 1 | መስከረም |  |
| Month 2 | ጥቅምት |  |
| Month 3 | ኅዳር |  |
| Month 4 | ታኅሣሥ |  |
| Month 5 | ጥር |  |
| Month 6 | የካቲት |  |
| Month 7 | መጋቢት |  |
| Month 8 | ሚያዝያ |  |
| Month 9 | ግንቦት |  |
| Month 10 | ሰኔ |  |
| Month 11 | ሐምሌ |  |
| Month 12 | ነሐሴ |  |
| Month 13 | ጳጉሜን |  |

Checked by (name and date): ______________________

## Afaan Oromo

### Whole messages

1. Ada'aa: Wiixata-Jimaata rooba cimaatu eegama (carraa ol'aanaa). Boo'oo bishaanii qulqulleessaa, suphaa. -Meetiroloojii
2. Ada'aa: Roobni Ganna Wiixata-Jimaata ni jalqaba (carraa guddaa). Lafa qopheessaa, yeroon facaasaa. -Meetiroloojii
3. Ada'aa: Wiixata-Jimaata ni rooba, booda ni goga (carraa gidduu). Lafa qopheessaa, facaasuuf eegaa. -Meetiroloojii
4. Ada'aa: Wiixata-Jimaata roobni hin eegamu (carraan goguu guddaa). Bishaanii fi jiidha biyyee qusadhaa. -Meetiroloojii
5. Ada'aa: Wiixata-Jimaata roobni hin jiru (carraan goguu guddaa). Midhaan gahe yeroon haamaa, kuusaa. -Meetiroloojii
6. Ada'aa: Torban kana roobni baay'een hin eegamu (carraan goguu ol'aanaa). Bishaan qusadhaa. -Meetiroloojii
7. Ada'aa: Torban kana Kibxata, Roobii fi Jimaata ni rooba (carraa guddaa). Bishaan roobaa kuusaa. -Meetiroloojii
8. Ada'aa: Torban kana guyyoota 3 ni rooba (carraa guddaa). Bishaan maasii keessa ciise baasaa. -Meetiroloojii

The first one as a voice call:

> Akkam jirtu. Kun ergaa haala qilleensaa qonnaan bultoota aanaa Ada'aatiif ergame dha. Wiixata Waxabajjii 15 irraa hanga Jimaata Waxabajjii 19tti rooba cimaatu eegama, carraa ol'aanaa dha. Boo'oo bishaanii qulqulleessaa, suphaa. Odeeffannoon kun kan Inistiitiyuutii Meetiroloojii Itoophiyaati. Galatoomaa.

### Statements

| English meaning | Draft | Status | OK, or better wording |
| --- | --- | --- | --- |
| no rain is expected {days} | {days} roobni hin eegamu | Draft |  |
| it stays dry {days} | {days} roobni hin jiru | Draft |  |
| heavy rain is expected on {days} | {days} rooba cimaatu eegama | Draft |  |
| not much rain is expected this week | Torban kana roobni baay'een hin eegamu | Draft |  |
| this week rain is expected on {days} | Torban kana {days} ni rooba | Draft |  |
| this week rain is expected on {count} days | Torban kana guyyoota {count} ni rooba | Draft |  |
| the {season} rains start on {days} | Roobni {season} {days} ni jalqaba | Draft |  |
| it rains on {days}, but dry days follow | {days} ni rooba, booda ni goga | Draft |  |

### Actions

| English meaning | Draft | Status | OK, or better wording |
| --- | --- | --- | --- |
| Use water and soil moisture sparingly. | Bishaanii fi jiidha biyyee qusadhaa. | Draft |  |
| Harvest and store ripe crops on time. | Midhaan gahe yeroon haamaa, kuusaa. | Draft |  |
| Clean and repair the drainage channels. | Boo'oo bishaanii qulqulleessaa, suphaa. | Draft |  |
| Use water sparingly. | Bishaan qusadhaa. | Draft |  |
| Collect and store rainwater. | Bishaan roobaa kuusaa. | Draft |  |
| Drain standing water from the fields. | Bishaan maasii keessa ciise baasaa. | Draft |  |
| Prepare the land and sow on time. | Lafa qopheessaa, yeroon facaasaa. | Draft |  |
| Prepare the land, and wait with sowing. | Lafa qopheessaa, facaasuuf eegaa. | Draft |  |

### Words

| English meaning | Draft | Status | OK, or better wording |
| --- | --- | --- | --- |
| the chance of dry weather is high | carraan goguu guddaa | Draft |  |
| the chance of dry weather is medium | carraan goguu gidduu | Draft |  |
| the chance of dry weather is very high | carraan goguu ol'aanaa | Draft |  |
| the chance of rain is high | carraa guddaa | Draft |  |
| the chance of rain is medium | carraa gidduu | Draft |  |
| the chance of rain is very high | carraa ol'aanaa | Draft |  |
| Only a test | Yaalii qofa | Draft |  |
| Meteorology (as the sender) | Meetiroloojii | Draft |  |
| This is a test. It is not an official forecast. | Kun yaalii dha, raaga ofiisaa miti. | Draft |  |
| This information is from the Ethiopian Meteorological Institute. | Odeeffannoon kun kan Inistiitiyuutii Meetiroloojii Itoophiyaati. | Draft |  |

### Frames

| English meaning | Draft | Status | OK, or better wording |
| --- | --- | --- | --- |
| {source} Thank you for listening. | {source} Waan nu dhaggeeffattaniif galatoomaa. | Draft |  |
| {woreda}: {statement}, {confidence}. {action} | {woreda}: {statement}, {confidence} dha. {action} | Draft |  |
| Greetings to the farmers of {zone} zone. Here is this week's weather. | Nagaa keessan qonnaan bultoota godina {zone}. Haalli qilleensaa torban kanaa akka armaan gadiiti. | Draft |  |
| {woreda}: {statement} ({confidence}). {action} -{source} | {woreda}: {statement} ({confidence}). {action} -{source} | Draft |  |
| Hello. This is a weather message for the farmers of {woreda} woreda. {statement}, {confidence}. {action} {source} Thank you. | Akkam jirtu. Kun ergaa haala qilleensaa qonnaan bultoota aanaa {woreda}tiif ergame dha. {statement}, {confidence} dha. {action} {source} Galatoomaa. | Draft |  |

### Names

| English | Draft | OK, or better wording |
| --- | --- | --- |
| Ada'a | Ada'aa |  |
| Adama | Adaamaa |  |
| Adama Town | Magaalaa Adaamaa |  |
| Adami Tulu Jido Kombolcha | Adaamii Tulluu Jiddoo Kombolchaa |  |
| Batu Town | Magaalaa Baatuu |  |
| Bishoftu Town | Magaalaa Bishooftuu |  |
| Bora | Booraa |  |
| Boset | Boosat |  |
| Dugda | Dugdaa |  |
| Fentale | Fantaallee |  |
| Gimbichu | Gimbichuu |  |
| Liben Chukala | Liiban Cuqqaalaa |  |
| Lume | Lumee |  |
| Belg | Arfaasaa |  |
| Kiremt | Ganna |  |
| Bega | Bona |  |
| Barley | Garbuu |  |
| Chickpea | Shumburaa |  |
| Haricot bean | Boloqqee |  |
| Maize | Boqqolloo |  |
| Teff | Xaafii |  |
| Wheat | Qamadii |  |
| Monday | Wiixata |  |
| Tuesday | Kibxata |  |
| Wednesday | Roobii |  |
| Thursday | Kamisa |  |
| Friday | Jimaata |  |
| Saturday | Sanbata |  |
| Sunday | Dilbata |  |
| Month 1 | Fulbaana |  |
| Month 2 | Onkololeessa |  |
| Month 3 | Sadaasa |  |
| Month 4 | Muddee |  |
| Month 5 | Amajjii |  |
| Month 6 | Guraandhala |  |
| Month 7 | Bitootessa |  |
| Month 8 | Eebila |  |
| Month 9 | Caamsaa |  |
| Month 10 | Waxabajjii |  |
| Month 11 | Adoolessa |  |
| Month 12 | Hagayya |  |
| Month 13 | Qaammee |  |

Checked by (name and date): ______________________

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

### Agreement, read to a farmer at registration

In English: We'll send you weather and farming messages by SMS and phone call. We keep only your phone number, name, language and kebele, and whether you're a woman or young if you want to say. We give them to nobody else. The messages are free. You can answer 1 if a message helped you, or 2 if it didn't. You can stop at any time, and have your details deleted, by sending the word to stop or by telling your development agent. Do you agree?

> የአየር ሁኔታና የእርሻ መልእክቶችን በአጭር መልእክት (SMS) እና በስልክ ጥሪ እንልክልዎታለን። የምንይዘው ስልክ ቁጥርዎን፣ ስምዎን፣ ቋንቋዎንና ቀበሌዎን፣ ፈቃደኛ ከሆኑም ፆታዎንና የዕድሜ ክልልዎን ብቻ ነው። ለሌላ ለማንም አንሰጥም። መልእክቶቹ ነፃ ናቸው። መልእክቱ ከጠቀመዎት 1፣ ካልጠቀመዎት 2 ብለው መመለስ ይችላሉ። «አቁም» ብለው በመላክ ወይም ለልማት ጣቢያ ሠራተኛዎ በመንገር በማንኛውም ጊዜ ማቆምና መረጃዎን ማስጠፋት ይችላሉ። ይስማማሉ?

### Telegram bot for development agents

| English meaning | Draft | OK, or better wording |
| --- | --- | --- |
| This bot is for development agents. Ask your woreda office for a code, then send: /start CODE | ይህ ቦት ለልማት ጣቢያ ሠራተኞች ነው። ከወረዳ ጽሕፈት ቤትዎ ኮድ ጠይቀው /start ኮድ ብለው ይላኩ። |  |
| This code doesn't work. It may be old or already used. Ask your woreda office for a new one. | ይህ ኮድ አይሠራም። ጊዜው ያለፈበት ወይም ጥቅም ላይ የዋለ ሊሆን ይችላል። ከወረዳ ጽሕፈት ቤትዎ አዲስ ኮድ ይጠይቁ። |  |
| Your access was switched off. Ask your woreda office. | መዳረሻዎ ተቋርጧል። የወረዳ ጽሕፈት ቤትዎን ይጠይቁ። |  |
| Welcome, {name}. You're linked to {woreda} woreda. | እንኳን ደህና መጡ {name}። ከ{woreda} ወረዳ ጋር ተገናኝተዋል። |  |
| Which language should I use? | በየትኛው ቋንቋ ልጠቀም? |  |
| What would you like to do? | ምን ማድረግ ይፈልጋሉ? |  |
| This week's messages | የዚህ ሳምንት መልእክቶች |  |
| Report from the field | የመስክ ሪፖርት |  |
| Register a farmer | አርሶ አደር መዝግብ |  |
| Change language | ቋንቋ ቀይር |  |
| There are no approved messages for {woreda} this week. | ለ{woreda} በዚህ ሳምንት የጸደቀ መልእክት የለም። |  |
| Forecast in mm: {days} | ትንበያ በሚ.ሜ፦ {days} |  |
| The advice comes from: {source} | ምክሩ የተወሰደው ከ፦ {source} |  |
| Test message for a demo | ለማሳያ የተዘጋጀ የሙከራ መልእክት |  |
| What do you want to report? | ምን ማሳወቅ ይፈልጋሉ? |  |
| Rain | ዝናብ |  |
| Planting | ዘር |  |
| Pest or disease | ተባይ ወይም በሽታ |  |
| How much rain fell in the last 24 hours? | ባለፉት 24 ሰዓታት ምን ያህል ዘነበ? |  |
| None | አልዘነበም |  |
| A little | ጥቂት |  |
| Good rain | ጥሩ ዝናብ |  |
| Heavy, with damage | ከባድ፣ ጉዳት ያደረሰ |  |
| Which crop? | የትኛው ሰብል? |  |
| Another crop | ሌላ ሰብል |  |
| How much of the land is planted? | ምን ያህሉ መሬት ተዘርቷል? |  |
| Nothing yet | ገና አልተዘራም |  |
| About a quarter | ሩብ ያህሉ |  |
| About half | ግማሽ ያህሉ |  |
| About three quarters | ሦስት አራተኛ ያህሉ |  |
| All of it | ሁሉም |  |
| Send a photo of it, or press Skip. | ፎቶ ይላኩ ወይም «ዝለል» ይጫኑ። |  |
| Where is it? Write the kebele's name or share your location. | የት ነው? የቀበሌውን ስም ይጻፉ ወይም ያሉበትን ቦታ ያጋሩ። |  |
| Anything to add? Write it, or press Skip. | የሚጨምሩት አለ? ይጻፉ ወይም «ዝለል» ይጫኑ። |  |
| Skip | ዝለል |  |
| Thank you. Your report was sent to the woreda office. | እናመሰግናለን። ሪፖርትዎ ለወረዳ ጽሕፈት ቤት ተልኳል። |  |
| Which language does the farmer want? | አርሶ አደሩ በየትኛው ቋንቋ ይፈልጋሉ? |  |
| Read this to the farmer. Do they agree? | ይህን ለአርሶ አደሩ ያንብቡ። ይስማማሉ? |  |
| Yes | አዎ |  |
| No | አይ |  |
| All right. Nothing was saved. | እሺ። ምንም አልተመዘገበም። |  |
| What's the farmer's mobile number? I delete your message once I've read it. | የአርሶ አደሩ ሞባይል ቁጥር ስንት ነው? መልእክትዎን ካነበብኩ በኋላ እሰርዘዋለሁ። |  |
| This isn't an Ethiopian mobile number. It should look like 0911 234567. | ይህ የኢትዮጵያ ሞባይል ቁጥር አይደለም። 0911 234567 የሚመስል መሆን አለበት። |  |
| Which kebele? | የትኛው ቀበሌ? |  |
| What's the farmer's name? You can skip this. | የአርሶ አደሩ ስም ማን ነው? መዝለል ይችላሉ። |  |
| Is the farmer a woman or a man? You can skip this. | ሴት ናቸው ወይስ ወንድ? መዝለል ይችላሉ። |  |
| Woman | ሴት |  |
| Man | ወንድ |  |
| Is the farmer 15 to 29 years old? You can skip this. | ዕድሜያቸው ከ15 እስከ 29 ነው? መዝለል ይችላሉ። |  |
| Registered. The farmer gets the next message. | ተመዝግቧል። የሚቀጥለው መልእክት ይደርሳቸዋል። |  |
| This farmer couldn't be registered. The number may already be on the list. | ይህን አርሶ አደር መመዝገብ አልተቻለም። ቁጥሩ ቀድሞ ተመዝግቦ ሊሆን ይችላል። |  |
| Stopped. Nothing was saved. | ተቋርጧል። ምንም አልተመዘገበም። |  |
| That button belongs to an earlier question. | ይህ አዝራር የቀድሞ ጥያቄ ነው። |  |
| I didn't understand that. | አልገባኝም። |  |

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

### Agreement, read to a farmer at registration

In English: We'll send you weather and farming messages by SMS and phone call. We keep only your phone number, name, language and kebele, and whether you're a woman or young if you want to say. We give them to nobody else. The messages are free. You can answer 1 if a message helped you, or 2 if it didn't. You can stop at any time, and have your details deleted, by sending the word to stop or by telling your development agent. Do you agree?

> Ergaa haala qilleensaa fi qonnaa SMS fi bilbilaan isiniif ergina. Kan nuti galmeessinu lakkoofsa bilbilaa, maqaa, afaanii fi ganda keessan qofa, yoo feetan immoo saalaa fi umurii keessan. Nama biraatti hin kenninu. Ergaan kun bilisa. Ergaan yoo isin fayyade 1, yoo isin hin fayyadne immoo 2 jettanii deebisuu dandeessu. Yeroo barbaaddanitti DHAABI jettanii erguudhaan yookaan hojjetaa misoomaa keessanitti himuudhaan dhaabuu fi odeeffannoo keessan haqsiisuu dandeessu. Ni walii galtuu?

### Telegram bot for development agents

| English meaning | Draft | OK, or better wording |
| --- | --- | --- |
| This bot is for development agents. Ask your woreda office for a code, then send: /start CODE | Botiin kun kan hojjettoota misoomaati. Waajjira aanaa keessan irraa koodii gaafadhaatii /start KOODII jedhaa ergaa. |  |
| This code doesn't work. It may be old or already used. Ask your woreda office for a new one. | Koodiin kun hin hojjetu. Yeroon isaa darbee yookaan itti fayyadamamee ta'uu danda'a. Waajjira aanaa keessan irraa koodii haaraa gaafadhaa. |  |
| Your access was switched off. Ask your woreda office. | Hayyamni keessan addaan citeera. Waajjira aanaa keessan gaafadhaa. |  |
| Welcome, {name}. You're linked to {woreda} woreda. | Baga nagaan dhuftan {name}. Aanaa {woreda} waliin wal qunnamsiifamtaniittu. |  |
| Which language should I use? | Afaan kamiin haa fayyadamu? |  |
| What would you like to do? | Maal gochuu barbaaddu? |  |
| This week's messages | Ergaawwan torban kanaa |  |
| Report from the field | Gabaasa dirree |  |
| Register a farmer | Qonnaan bulaa galmeessi |  |
| Change language | Afaan jijjiiri |  |
| There are no approved messages for {woreda} this week. | Torban kana ergaan {woreda}f mirkanaa'e hin jiru. |  |
| Forecast in mm: {days} | Tilmaama mm: {days} |  |
| The advice comes from: {source} | Gorsi kun kan fudhatame: {source} |  |
| Test message for a demo | Ergaa yaalii agarsiisaaf qophaa'e |  |
| What do you want to report? | Maal gabaasuu barbaaddu? |  |
| Rain | Rooba |  |
| Planting | Facaasaa |  |
| Pest or disease | Ilbiisa yookaan dhukkuba |  |
| How much rain fell in the last 24 hours? | Sa'aatii 24 darbetti hammam roobe? |  |
| None | Hin roobne |  |
| A little | Xiqqoo |  |
| Good rain | Rooba gaarii |  |
| Heavy, with damage | Cimaa, miidhaa geessise |  |
| Which crop? | Midhaan kami? |  |
| Another crop | Midhaan biraa |  |
| How much of the land is planted? | Lafa keessaa hammamtu facaafame? |  |
| Nothing yet | Hin facaafamne |  |
| About a quarter | Kurmaana |  |
| About half | Walakkaa |  |
| About three quarters | Kurmaana sadii |  |
| All of it | Hunda |  |
| Send a photo of it, or press Skip. | Suuraa isaa ergaa yookaan 'Irra darbi' tuqaa. |  |
| Where is it? Write the kebele's name or share your location. | Eessa? Maqaa gandaa barreessaa yookaan bakka jirtan qoodaa. |  |
| Anything to add? Write it, or press Skip. | Wanti dabaltan jiraa? Barreessaa yookaan 'Irra darbi' tuqaa. |  |
| Skip | Irra darbi |  |
| Thank you. Your report was sent to the woreda office. | Galatoomaa. Gabaasni keessan gara waajjira aanaatti ergameera. |  |
| Which language does the farmer want? | Qonnaan bulaan afaan kam barbaadu? |  |
| Read this to the farmer. Do they agree? | Kana qonnaan bulaaf dubbisaa. Ni walii galuu? |  |
| Yes | Eeyyee |  |
| No | Lakki |  |
| All right. Nothing was saved. | Tole. Homtuu hin galmoofne. |  |
| What's the farmer's mobile number? I delete your message once I've read it. | Lakkoofsi bilbila qonnaan bulaa meeqa? Ergaa keessan ergan dubbisee booda nan haqa. |  |
| This isn't an Ethiopian mobile number. It should look like 0911 234567. | Kun lakkoofsa bilbila mobaayilaa Itoophiyaa miti. Akka 0911 234567 ta'uu qaba. |  |
| Which kebele? | Ganda kami? |  |
| What's the farmer's name? You can skip this. | Maqaan qonnaan bulaa eenyu? Irra darbuu dandeessu. |  |
| Is the farmer a woman or a man? You can skip this. | Dubartiidha moo dhiira? Irra darbuu dandeessu. |  |
| Woman | Dubartii |  |
| Man | Dhiira |  |
| Is the farmer 15 to 29 years old? You can skip this. | Umuriin isaanii 15 hanga 29 ti? Irra darbuu dandeessu. |  |
| Registered. The farmer gets the next message. | Galmaa'eera. Ergaan itti aanu isaan ga'a. |  |
| This farmer couldn't be registered. The number may already be on the list. | Qonnaan bulaa kana galmeessuun hin danda'amne. Lakkoofsi duraan galmaa'ee ta'uu danda'a. |  |
| Stopped. Nothing was saved. | Dhaabbateera. Homtuu hin galmoofne. |  |
| That button belongs to an earlier question. | Qabduun kun kan gaaffii duraaniiti. |  |
| I didn't understand that. | Naaf hin galle. |  |

Checked by (name and date): ______________________

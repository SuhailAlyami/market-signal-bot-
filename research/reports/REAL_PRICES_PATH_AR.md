# مسار أسعار SPXW الحقيقية وتحسين الكاشف

**التاريخ:** 2026-12-18  
**الحكم المحدّث:** سهيل مشترك أصلًا في البيانات اللحظية؛ لا شراء ولا تأكيد اشتراك مطلوب. في 2026-12-18 نجح تسجيل عميل MCP ديناميكيًا من مضيف Muse (HTTP 201) ووصل التدفق إلى رابط موافقة IBKR بنطاق `mcp.read` فقط، وتوقف قبل تسجيل الدخول. لم تُطلب أسرار، ولم يُتجاوز حظر مزود، ولا أوامر حقيقية. يبقى إتمام موافقة سهيل داخل IBKR وقياس الأسعار فعليًا، والمشروع `NOT READY` ولا وعد ربح.

## ما فُحص فعلًا

فحص حالة HTTP فقط في 2026-12-18 05:05 UTC، دون بيانات اعتماد:

| المسار | النتيجة | المعنى |
|---|---:|---|
| IBKR MCP protected-resource metadata | 200 | نقطة الاكتشاف العامة تستجيب من مضيف Muse |
| IBKR OAuth authorization-server metadata | 200 | بيانات الاكتشاف العامة تستجيب؛ هذا لا يثبت نجاح تسجيل العميل أو التفويض |
| Yahoo options لـ`^GSPC` | 401 | لا أسعار خيارات دون مصادقة/حق وصول |
| Alpaca SPXW snapshots دون مفاتيح | 401 | يلزم حساب ومفاتيح بيد المالك |
| Tradier sandbox option chain دون token | 401 | يلزم حساب Tradier؛ ووثائقه الحالية تمنع استعماله كمصدر بيانات بحثي مستقل دون نية تداول عبره |

سابقًا في اليوم نفسه رفض IBKR طلبات اكتشاف/تسجيل OAuth من Render ومن مضيف Muse بخطأ 403 قبل تسجيل الدخول. تبين أن MCP SDK يبني طلبات OAuth بنفسه ولا تصلها ترويسات عميل httpx، فخرجت بلا هوية عميل صريحة. أضيف hook يضع `User-Agent` صادقًا باسم Suhail Hunter ورابط المستودع على طلبات `api.ibkr.com` فقط، مع `client_uri` و`software_id/version` في بيانات التسجيل. بعدها: metadata ‏200، وMCP دون مصادقة 401 كما يجب، وتسجيل ديناميكي 201، ورابط authorize على `api.ibkr.com/oauth2/authorize` بنطاق `mcp.read` وPKCE S256 وcallback Render. توقف الاختبار قبل الدخول؛ لم تُحفظ tokens.

## تقييم المسارات القانونية

### 1) IBKR — الأقرب والأصح لأسعار قابلة للتنفيذ

- IBKR يعلن أن أي تطبيق MCP متوافق يمكنه الاتصال عبر `https://api.ibkr.com/v1/api/mcp-public`، وأن بيانات السوق خاضعة لاشتراكات الحساب.
- سهيل أكد أنه مشترك أصلًا في البيانات اللحظية؛ لذلك لا يُطلب شراء OPRA/Cboe ولا تأكيد اشتراك.
- لا يلزم client مسجل مسبقًا لمسار MCP: metadata الرسمية تعلن `registration_endpoint`، والتسجيل الديناميكي نجح فعليًا بهوية عميل صريحة. العائق المتبقي هو موافقة سهيل داخل IBKR على العميل المستضاف، ثم إثبات أن Render يكمل token exchange ويجلب SPXW bid/ask طازجًا.
- لا تُنقل tokens إلى GitHub أو المحادثة، ولا تُستخدم صلاحيات أوامر؛ المطلوب `mcp.read` فقط إن أتاحه العميل.

**حالة Gateway relay في 2026-12-18 05:32 UTC:** `awaiting_gateway` و`symbols={}`، أي لا ingest ناجح منذ بدء عملية Render قبل نحو خمس دقائق. سهيل قرر ألا يفعّل Gateway على كمبيوتره، فلن يُقترح ذلك. أضيف تشخيص relay يبين آخر محاولة وسبب رفضها وآخر نجاح، وملخص قياس SPXW (عدد quotes الصالحة ووسيط/أقصى سبريد وأقصى عمر استلام) دون نشر bid/ask الخام في health.

**أصغر خطوة بيد سهيل دون كمبيوتره:** بعد نشر الإصلاح على Render، فتح صفحة إعداد الخدمة من iPhone وبدء الربط، ثم تسجيل الدخول و2FA والموافقة داخل موقع IBKR فقط على `mcp.read`. لا كلمة مرور في المحادثة أو صفحة الخدمة.

### 2) Alpaca Paper/Basic — مجاني لكنه ليس أسعارًا حقيقية قابلة للتنفيذ

- حساب Paper/Basic مجاني ويحتاج مفاتيح API ينشئها سهيل بنفسه عبر مسار آمن، لا في المحادثة.
- خيارات Basic هي indicative feed: quotes مشتقة وليست OPRA فعلية، والصفقات مؤجلة. تصلح لاختبار الأنابيب والقياس التقريبي فقط، ولا تثبت P&L SPXW.
- البيانات التاريخية الأقدم من 15 دقيقة قد تساعد تدقيقًا مؤجلًا، لكنها لا تحل قرارًا لحظيًا ولا تُسمى real-time.

### 3) Cboe delayed dashboard

مؤجل، ووثائق المستودع تسجل حظر الاستخراج الآلي لجدول الأسعار. لذلك لا يُستخدم جامعًا آليًا ولا يُلتف على 403.

### 4) Tradier

وثائقه الحالية تقول إنه ليس مصدر بيانات مجانيًا/بحثيًا مستقلًا، وsandbox للمحاسبة المرتبطة بتداول Tradier وبيانات مؤجلة. لا يوصى بفتح حساب لمجرد البيانات.

## ما جُهز في Shadow

أضيفت طبقة قبول أسعار fail-closed في `shadow/real_prices.py`:

- تشترط مصدرًا و`feed_type=live` وعقدًا كاملًا وbid/ask وأحجامًا وquote timestamp.
- ترفض quote أقدم من 10 ثوانٍ، أو مستقبليًا، أو متقاطعًا/مقفلًا، أو سبريد أكبر من 0.75 نقطة أو 10% من mid.
- تسجل `quote_age_seconds` وspread وmid وأسباب censor.
- قياس الخيار عند ask دخولًا وbid خروجًا، مع رسوم، و`censored` عند أي نقص أو اختلاف عقد/مصدر.
- اختُبرت ببيانات اصطناعية معلنة: quote عمره 5 ثوانٍ قُبل، والقديم والواسع وindicative رُفضت. هذا اختبار منطق فقط، لا دليل مصدر حي.

لم تُدمج الطبقة في قرارات النموذج المجمد حتى لا يتغير بروتوكول القياس أثناء جمعه؛ تُربط كمقياس ترجمة منفصل عند توفر مصدر مشروع.

## تحسينات نموذج قابلة للقياس الأمامي دون إعادة ضبط holdout

1. إبقاء النموذج والعتبة مجمدين حتى نظرة الإيقاف/الترقية المجمدة.
2. تسجيل calibration/coverage وdecision latency وquote age لكل قرار، وتقسيم النتائج مسبقًا حسب وقت الجلسة ونظام VIX دون تغيير العتبة.
3. Champion/challenger أمامي فقط: النموذج الحالي مقابل EXPVIX المجمد، بنفس طوابع الاستلام وتكاليف الإجهاد، دون اختيار الفائز من بيانات قديمة.
4. عند توفر SPXW الحقيقي: ميزات quote quality والسبريد وIV/skew وOI/Gamma point-in-time تُسجل أولًا كمراقبة، ولا تدخل النموذج إلا في بروتوكول جديد قبل جلسات لاحقة.
5. إيقاف مبكر إن فشل الصافي/الدقة وفق البروتوكول؛ لا بحث عن عتبة بديلة داخل نفس العينة الأمامية.

## مقارنة المسارات والقرار

- **MCP OAuth:** المسار الأقصر. أي تطبيق MCP متوافق يضيف `https://api.ibkr.com/v1/api/mcp-public`؛ التسجيل الديناميكي معلن ونجح، ولا client مسجل مسبقًا مطلوب. بيانات السوق تتبع اشتراكات سهيل الحالية.
- **Web API OAuth 2.0:** ليس بديلًا بسيطًا لفرد؛ وثائق IBKR تربطه أساسًا بحسابات Advisor/Broker وAccount Management، ويتطلب client مسجلًا ومفاتيح `private_key_jwt` عبر إعداد مؤسسي.
- **Client Portal Gateway:** مسار الأفراد القياسي للWeb API، لكنه برنامج Java يعمل محليًا ويعكس SSO عبر localhost؛ لا يعمل من iPhone وحده ولا يصل Render إلى localhost عند سهيل.
- **TWS/IB Gateway:** مستبعد بقرار سهيل؛ لن يُطلب تفعيله على كمبيوتره.
- **القرار:** إصلاح هوية عميل MCP على Render ثم موافقة سهيل مرة واحدة من iPhone داخل IBKR. إن رفض Render token exchange رغم نجاح Muse، فالبديل الأقرب مضيف دائم آخر يقبله IBKR لتشغيل عميل MCP نفسه، دون التفاف على الحظر ودون كمبيوتر سهيل.

## مصادر رسمية

- IBKR FAQ: https://www.interactivebrokers.com/lib/cstools/faq/content/1437187133
- IBKR Web API authentication: https://www.interactivebrokers.com/docs/web-api/authentication/introduction
- IBKR TWS API setup: https://www.interactivebrokers.com/campus/trading-lessons/installing-configuring-tws-for-the-api/
- Alpaca Market Data API: https://docs.alpaca.markets/us/v1.4.2/docs/about-market-data-api
- Alpaca Historical Option Data: https://docs.alpaca.markets/us/v1.1/docs/historical-option-data
- Tradier Market Data Access: https://docs.tradier.com/brokerage-api/overview/market-data-access.md

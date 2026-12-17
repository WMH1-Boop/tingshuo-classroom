/* ==========================================================================
   data.js —— 演示数据（全部为静态示例内容，不依赖后端）
   ========================================================================== */

window.APP = window.APP || {};

APP.data = (function () {
  const student = {
    name: '阮氏兰',
    vi: 'Nguyễn Thị Lan',
    class: '中文 2024 级 1 班',
    sid: '202401137',
    points: 1280,
    streak: 7,
    level: '进阶',
    avatar: '兰',
    today: { minutes: 26, target: 30, sections: 2 }
  };

  /* ------------------------------------------------ 课程 */

  /* 课程只有一种模型：示例课也是「系统预置的已发布成品」，
     只是带 isSample 标记（不可删除、可复制改编）。列表按教学顺序排，不分组。 */
  const courses = [
    {
      id: 'l1', cover: 'l1', isSample: true, kind: '示例课',
      name: '第 1 课 画家和他的孙女',
      topic: '家庭 · 代际 · 叙事',
      source: '课本第 1 课',
      desc: '通过祖孙之间的对话，练习声调辨认与「把」字句复述。',
      done: 5, total: 6, opened: true,
      tags: ['声调', '把字句']
    },
    {
      id: 'l2', cover: 'l2', isSample: true, kind: '示例课',
      name: '第 2 课 最好的年龄',
      topic: '人生阶段 · 观点表达',
      source: '课本第 2 课',
      desc: '讨论不同年龄的优势，重点在「是……的」强调句与语气停顿。',
      done: 3, total: 6, opened: true,
      tags: ['强调句', '停顿']
    },
    {
      id: 'l3', cover: 'l3', isSample: true, kind: '示例课',
      name: '第 3 课 交换人生',
      topic: '假设 · 想象 · 转折',
      source: '课本第 3 课',
      desc: '围绕假设情景展开听说，训练语篇连贯与转折连接词。',
      done: 0, total: 6, opened: true,
      tags: ['假设', '转折']
    },
  ];

  /* ------------------------------------------------ 六个任务 */

  const sections = [
    {
      key: 'voice', no: '01', name: '语音感知', color: 'var(--teal)',
      desc: '辨声调 · 辨送气 · 辨韵母开口度与鼻音尾',
      tasks: ['听音辨调', '送气对比', '跟读调形'],
      spoken: '跟读打分',
      hint: '三段音频，先听后看。答错只给听觉方向提示，不直接公布答案。',
      minutes: 6, done: true
    },
    {
      key: 'hanzi', no: '02', name: '汉字认读', color: 'var(--gold)',
      desc: '翻牌配对 · 听音选字 · 汉越音差异',
      tasks: ['翻牌配对', '听音选字', '汉越音提示'],
      spoken: '跟读打分',
      hint: '先完成汉字与拼音的配对，再听音选字，最后跟读录音。',
      minutes: 5, done: true
    },
    {
      key: 'words', no: '03', name: '词语听辨', color: 'var(--violet)',
      desc: '听词归类 · 近义听辨 · 听句补词',
      tasks: ['听词归类', '近义听辨', '听句补词'],
      spoken: '跟读打分',
      hint: '三项全部以音频作答，文字只在作答后出现；播完才显示词形，错了可重听。',
      minutes: 6, done: true
    },
    {
      key: 'sentence', no: '04', name: '句子操练', color: 'var(--blue)',
      desc: '听句选义 · 语序对比 · 听问即答',
      tasks: ['听句选义', '词块组句', '语序对比'],
      spoken: '听问即答',
      hint: '重点是定语状语的语序位置：移位句与原句连播，判断差别在哪。',
      minutes: 7, done: false
    },
    {
      key: 'passage', no: '05', name: '篇章听读', color: 'var(--coral)',
      desc: '整篇听读 · 影子跟读 · 听后改述',
      tasks: ['整篇听读', '听力判断', '影子跟读'],
      spoken: '影子跟读 + 听后改述',
      hint: '先完整听一遍，再逐句回放；跟读与改述两段录音都完成才算达标。',
      minutes: 9, done: false
    },
    {
      key: 'social', no: '06', name: '情景交际', color: 'var(--sage)',
      desc: '角色对话 · 看图口述 · 轮次接续',
      tasks: ['人机 / 双人', '关键词支架', '星级自评'],
      spoken: '角色对话 + 看图口述',
      hint: '本课配套交际任务卡：只给关键词不给句子，每轮都要开口应答。',
      minutes: 8, done: false
    }
  ];

  /* 语音感知 —— 听音辨调 */
  const toneQuestion = {
    audio: 'shū',
    prompt: '听音频，选出你听到的音节声调',
    options: [
      { key: 'A', text: '书', py: 'shū', tone: 1, right: true },
      { key: 'B', text: '熟', py: 'shú', tone: 2 },
      { key: 'C', text: '属', py: 'shǔ', tone: 3 },
      { key: 'D', text: '树', py: 'shù', tone: 4 }
    ],
    tip: '第一声是高平调，起音高、全程不降；第四声从高到低快速下降。',
    vi: 'Thanh 1 là cao - bằng, giữ nguyên độ cao. Thanh 4 đi từ cao xuống thấp rất nhanh.'
  };

  const aspirated = {
    prompt: '下面两个音，哪一个是送气音？',
    options: [
      { key: 'A', text: 'bào', py: '报', right: false, air: '不送气' },
      { key: 'B', text: 'pào', py: '泡', right: true, air: '送气' }
    ],
    tip: '把手掌放在嘴前，能明显感到气流的是送气音 p、t、k。',
    vi: 'Đặt tay trước miệng: nếu cảm nhận rõ luồng khí thì đó là âm bật hơi (p, t, k).'
  };

  /* 汉字认读 */
  const hanziPairs = [
    { hz: '画家', py: 'huàjiā', vi: 'hoạ gia' },
    { hz: '孙女', py: 'sūnnǚ', vi: 'tôn nữ' },
    { hz: '年龄', py: 'niánlíng', vi: 'niên linh' },
    { hz: '交换', py: 'jiāohuàn', vi: 'giao hoán' },
    { hz: '皱纹', py: 'zhòuwén', vi: 'trứu văn' },
    { hz: '骄傲', py: 'jiāo’ào', vi: 'kiêu ngạo' }
  ];

  const hanziPick = {
    prompt: '听音频，选出对应的汉字',
    audio: 'zhòu — 皱纹的皱',
    options: [
      { key: 'A', text: '皱', right: true },
      { key: 'B', text: '绉' },
      { key: 'C', text: '骤' },
      { key: 'D', text: '宙' }
    ],
    vi: '「皱」zhòu 与汉越音 trứu 对应，注意与「骤」zhòu 同音不同义。'
  };

  /* 词语听辨 */
  const wordFamily = {
    prompt: '选出全部属于「家庭成员」的词语（多选）',
    options: ['孙女', '爷爷', '邻居', '妈妈', '画家', '同学'],
    answers: ['孙女', '爷爷', '妈妈']
  };

  const confusing = {
    prompt: '她 eighty 岁了，可是 ______ 还很小。',
    options: [
      { key: 'A', text: '年龄', right: false },
      { key: 'B', text: '年纪', right: false },
      { key: 'C', text: '心态', right: true },
      { key: 'D', text: '年代', right: false }
    ],
    tip: '「年龄 / 年纪」指岁数，「年代」指时期，「心态」指心理状态。'
  };

  const cloze = {
    prompt: '爷爷把画挂在墙上，脸上露出了 ______ 的笑容。',
    options: [
      { key: 'A', text: '骄傲', right: true },
      { key: 'B', text: '骄气', right: false },
      { key: 'C', text: '傲气', right: false }
    ],
    tip: '「骄傲」可以是褒义（自豪），「傲气」偏贬义。'
  };

  /* 句子操练 */
  const sentencePick = {
    prompt: '听句子，选出正确的中文含义',
    audio: '爷爷把画挂在了墙上。',
    options: [
      { key: 'A', text: '爷爷站在墙前面看画', right: false },
      { key: 'B', text: '爷爷把画挂到了墙上', right: true },
      { key: 'C', text: '爷爷把墙上的画取下来', right: false }
    ],
    tip: '「把 + 宾语 + 动词 + 在 / 到 + 处所」表示处置并确定位置。'
  };

  const buildSentence = {
    prompt: '用下面的词块组成一句话',
    blocks: ['爷爷', '把', '那幅画', '挂', '在', '墙上', '了'],
    answer: ['爷爷', '把', '那幅画', '挂', '在', '墙上', '了'],
    tip: '越南语常把处所放在动词前，汉语「把」字句必须把宾语提到动词前。',
    vi: 'Tiếng Việt thường đặt nơi chốn trước động từ; câu chữ 把 trong tiếng Trung phải đưa tân ngữ lên trước động từ.'
  };

  const corePatterns = [
    { p: '把 + O + V + 在 / 到 + Place', e: '爷爷把画挂在了墙上。' },
    { p: '是……的（强调时间/地点/方式）', e: '这幅画是去年画的。' },
    { p: '越……越……', e: '孙女越画越有想法。' }
  ];

  /* 篇章听读 */
  const passage = {
    title: '画家和他的孙女',
    sentences: [
      { t: '爷爷是一位画家，画了四十年的画。', d: 4 },
      { t: '他的孙女今年八岁，也喜欢画画。', d: 4 },
      { t: '有一天，孙女把爷爷的画改了几笔。', d: 5 },
      { t: '爷爷看了很久，没有生气，反而笑了。', d: 5 },
      { t: '他说：你画得比我自由。', d: 4 }
    ],
    text: '爷爷是一位画家，画了四十年的画。他的孙女今年八岁，也喜欢画画。有一天，孙女把爷爷的画改了几笔。爷爷看了很久，没有生气，反而笑了。他说：你画得比我自由。',
    judge: [
      { q: '爷爷画了三十年的画。', right: false, why: '原文是「四十年」。' },
      { q: '孙女改了爷爷的画，爷爷很生气。', right: false, why: '爷爷没有生气，反而笑了。' },
      { q: '爷爷认为孙女画得比自己自由。', right: true, why: '原文末句「你画得比我自由」。' }
    ]
  };

  /* 教师批注（学生端展示） */
  const teacherNote = {
    teacher: '王雪',
    at: '2 天前',
    section: '语音感知 · 跟读调形',
    text: '「妈」的第一声起音偏低，后半段掉下来了。可以对着音频再跟三遍，注意保持高平。',
    tags: ['声调', '第一声']
  };

  /* ------------------------------------------------ 专项工坊 */

  const radar = {
    labels: ['声调', '语音', '词汇', '语序', '交际'],
    mine: [62, 78, 84, 55, 70],
    prev: [48, 66, 74, 50, 58]
  };

  const wrongs = [
    { q: '「shū」辨调：误选第四声', src: '第 1 课 · 语音感知', times: 2, type: '声调' },
    { q: '送气音 p / b 混淆', src: '第 1 课 · 语音感知', times: 1, type: '语音' },
    { q: '「把」字句语序错误', src: '第 1 课 · 句子操练', times: 3, type: '语序' },
    { q: '「年龄 / 年纪」搭配', src: '第 2 课 · 词语听辨', times: 1, type: '词汇' }
  ];

  const workshops = [
    { id: 'w1', name: '声调训练营', desc: '四声辨认 · 调形跟读', icon: 'tone', color: 'teal', done: 3, total: 12, focus: '声调' },
    { id: 'w2', name: '送气 / 不送气辨析', desc: 'b-p · d-t · g-k 三组对立', icon: 'air', color: 'blue', done: 2, total: 9, focus: '语音' },
    { id: 'w3', name: '平翘舌与前后鼻音', desc: 'z-zh · c-ch · s-sh · in-ing', icon: 'zh', color: 'violet', done: 0, total: 10, focus: '语音' },
    { id: 'w4', name: '汉越音混淆字', desc: '借汉越音反推汉语读音', icon: 'vi', color: 'gold', done: 4, total: 8, focus: '词汇' },
    { id: 'w5', name: '同音近义词辨析', desc: '骄傲 / 傲气 · 年龄 / 年纪', icon: 'word', color: 'coral', done: 1, total: 11, focus: '词汇' },
    { id: 'w6', name: '语序专项', desc: '状语位置 · 把字句 · 定语顺序', icon: 'order', color: 'sage', done: 2, total: 14, focus: '语序' }
  ];

  /* ------------------------------------------------ 情景交际 */

  const scenes = [
    {
      id: 's1', cover: 's1', name: '自我介绍', en: 'Giới thiệu bản thân',
      goal: '向新同学介绍姓名、国籍、专业与爱好',
      role: '你：留学生　对方：中国同学',
      kw: ['我叫', '来自', '专业', '喜欢'],
      turns: [
        { who: 'other', text: '你好！我是这个班的班长，你叫什么名字？' },
        { who: 'me', text: '我叫阮氏兰，来自越南河内。' },
        { who: 'other', text: '你的名字很好听。你学什么专业？' },
        { who: 'me', text: '', hold: true }
      ]
    },
    {
      id: 's2', cover: 's2', name: '食堂点餐', en: 'Gọi món ở căng tin',
      goal: '说出菜品、数量，询问价格并付款',
      role: '你：学生　对方：食堂阿姨',
      kw: ['一份', '多少钱', '不要辣', '扫码'],
      turns: [
        { who: 'other', text: '同学，今天想吃点什么？' },
        { who: 'me', text: '阿姨，我要一份牛肉面，不要辣。' },
        { who: 'other', text: '好嘞，还要别的吗？' },
        { who: 'me', text: '', hold: true }
      ]
    },
    {
      id: 's3', cover: 's3', name: '问路指路', en: 'Hỏi đường',
      goal: '问清方向、距离，听懂「往左拐、直走」',
      role: '你：路人　对方：校园志愿者',
      kw: ['请问', '怎么走', '一直', '左手边'],
      turns: [
        { who: 'other', text: '同学，你好像在我路？需要帮忙吗？' },
        { who: 'me', text: '请问图书馆怎么走？' },
        { who: 'other', text: '一直往前走，到路口往左拐就到了。' },
        { who: 'me', text: '', hold: true }
      ]
    },
    {
      id: 's4', cover: 's4', name: '预约老师', en: 'Đặt lịch gặp giáo viên',
      goal: '说明来意、约定时间、确认地点',
      role: '你：学生　对方：王老师',
      kw: ['方便吗', '周四下午', '办公室', '请教'],
      turns: [
        { who: 'other', text: '你好，有什么事吗？' },
        { who: 'me', text: '王老师，我想请教一下发音的问题。' },
        { who: 'other', text: '可以，你什么时候方便？' },
        { who: 'me', text: '', hold: true }
      ]
    },
    {
      id: 's5', cover: 's5', name: '就医看病', en: 'Đi khám bệnh',
      goal: '描述症状、时长，听懂医嘱',
      role: '你：病人　对方：校医院医生',
      kw: ['嗓子疼', '两天了', '发烧', '吃药'],
      turns: [
        { who: 'other', text: '哪里不舒服？' },
        { who: 'me', text: '我嗓子疼，还有点儿咳嗽。' },
        { who: 'other', text: '这样多久了？有没有发烧？' },
        { who: 'me', text: '', hold: true }
      ]
    },
    {
      id: 's6', cover: 's6', name: '请假说明', en: 'Xin nghỉ học',
      goal: '说明原因、表达歉意、提出补课方案',
      role: '你：学生　对方：班主任',
      kw: ['请假', '因为', '补课', '抱歉'],
      turns: [
        { who: 'other', text: '今天怎么没来上课？' },
        { who: 'me', text: '老师，我想请两天假。' },
        { who: 'other', text: '出什么事了吗？' },
        { who: 'me', text: '', hold: true }
      ]
    }
  ];

  /* ------------------------------------------------ 学习测评 */

  const quiz = {
    title: '第 1 课 · 单元小测',
    count: 8,
    minutes: 12,
    types: '听力客观题 7 道 + 口语复述 1 道',
    last: { score: 82, full: 100, at: '3 天前' }
  };

  const report = {
    score: 82,
    rank: '—',
    dims: [
      { k: '声调', v: 62, prev: 48, color: 'var(--teal)' },
      { k: '语音', v: 78, prev: 66, color: 'var(--blue)' },
      { k: '词汇', v: 84, prev: 74, color: 'var(--violet)' },
      { k: '语序', v: 55, prev: 50, color: 'var(--coral)' },
      { k: '交际', v: 70, prev: 58, color: 'var(--gold)' }
    ],
    trend: [58, 62, 61, 70, 74, 82],
    trendLabels: ['第1周', '第2周', '第3周', '第4周', '第5周', '本周'],
    advice: [
      '声调仍是最大短板，建议本周完成「声调训练营」第 4—6 组。',
      '「把」字句语序错误率偏高，可在句子操练中重做第 2 题。',
      '词汇部分进步明显，可尝试挑战同音近义词辨析。'
    ]
  };

  /* ------------------------------------------------ 徽章 */

  const badges = [
    { id: 'tingyin', name: '听音入门', got: true, at: '10 月 12 日', how: '完成第一项语音感知' },
    { id: 'shizi', name: '识字能手', got: true, at: '10 月 19 日', how: '汉字配对全部正确' },
    { id: 'jushi', name: '句式搭手', got: false, how: '完成 5 次词块组句' },
    { id: 'kaikou', name: '开口达人', got: true, at: '昨天', how: '提交一次交际录音', isNew: true },
    { id: 'pianwu', name: '偏误克星', got: false, how: '清零一类高频偏误' },
    { id: 'danyuan', name: '单元通关', got: false, how: '一课六任务全部达标' }
  ];

  /* ------------------------------------------------ 教师端 */

  const teacher = {
    name: '王雪',
    title: '听说课主讲 · 中文 2024 级',
    avatar: '雪',
    kpi: [
      { k: '管理班级', v: 3, unit: '个', foot: '24 / 22 / 12 人' },
      { k: '课程总量', v: 6, unit: '门', foot: '已发布 4 · 待完善 2' },
      { k: '待批阅录音', v: 14, unit: '条', foot: '最久等待 1 天', trend: 'up' },
      { k: '班级完成率', v: 68, unit: '%', foot: '较上周 +6%', trend: 'up' },
      { k: '高频偏误', v: '声调', unit: '', foot: '占错题 41%' },
      { k: '本周新增素材', v: 5, unit: '份', foot: 'PDF 3 · 音频 2' }
    ]
  };

  const teacherCourses = [
    { id: 's1', cover: 'l1', name: '第 1 课 画家和他的孙女', status: '已发布', cls: '中文 2024 级 1 班', created: '09-01', students: 24, progress: 83, tags: ['声调', '把字句'], isSample: true },
    { id: 's2', cover: 'l2', name: '第 2 课 最好的年龄', status: '已发布', cls: '中文 2024 级 1 班', created: '09-01', students: 24, progress: 50, tags: ['强调句', '停顿'], isSample: true },
    { id: 's3', cover: 'l3', name: '第 3 课 交换人生', status: '已发布', cls: '未绑定', created: '09-01', students: 0, progress: 0, tags: ['假设', '转折'], isSample: true },
    { id: 't1', cover: 'c1', name: '第 4 课 租房', status: '已发布', cls: '中文 2024 级 1 班', created: '11-02', students: 24, progress: 62, tags: ['数字', '量词'] },
    { id: 't2', cover: 'c2', name: '第 6 课 面试', status: '已发布', cls: '中文 2024 级 1 班', created: '11-05', students: 22, progress: 12, tags: ['正式语体'] },
    { id: 't3', cover: 'l3', name: '第 5 课 城市与乡村', status: '待完善', cls: '未绑定', created: '11-06', students: 0, progress: 0, tags: ['对比'] },
    { id: 't4', cover: 'l1', name: '补充课 数字与价格', status: '待完善', cls: '未绑定', created: '11-07', students: 0, progress: 0, tags: ['数字'] },
    { id: 't5', cover: 'l2', name: '阶段复习 · 听说综合', status: '草稿', cls: '中文 2024 级 2 班', created: '11-08', students: 22, progress: 0, tags: ['综合'] },
  ];

  const classes = [
    { id: 'k1', name: '中文 2024 级 1 班', code: 'ZQ-2024-1A', students: 24, courses: 4, rate: 68, color: 'teal' },
    { id: 'k2', name: '中文 2024 级 2 班', code: 'ZQ-2024-1B', students: 22, courses: 3, rate: 54, color: 'blue' },
    { id: 'k3', name: '越南进修班（短期）', code: 'VN-2024-S2', students: 12, courses: 2, rate: 81, color: 'violet' }
  ];

  const classMembers = [
    { n: '阮氏兰', vi: 'Nguyễn Thị Lan', done: 7, total: 10, last: '2 小时前', color: 'teal' },
    { n: '陈光辉', vi: 'Trần Quang Huy', done: 9, total: 10, last: '昨天', color: 'blue' },
    { n: '范秋荷', vi: 'Phạm Thu Hà', done: 4, total: 10, last: '3 天前', color: 'coral' },
    { n: '黎明俊', vi: 'Lê Minh Tuấn', done: 10, total: 10, last: '2 小时前', color: 'violet' },
    { n: '黄美玲', vi: 'Hoàng Mỹ Linh', done: 2, total: 10, last: '5 天前', color: 'gold' }
  ];

  const reviewRows = [
    { s: '阮氏兰', av: '兰', color: 'teal', board: '语音感知', course: '第 1 课', sec: '跟读调形', at: '今天 09:24', dur: '0:18', done: false, err: [] },
    { s: '陈光辉', av: '辉', color: 'blue', board: '句子操练', course: '第 1 课', sec: '听问即答', at: '今天 08:51', dur: '0:26', done: true, err: ['语序'] },
    { s: '范秋荷', av: '荷', color: 'coral', board: '情景交际', course: '第 1 课', sec: '角色对话 · 人机', at: '昨天 21:03', dur: '0:42', done: false, err: [] },
    { s: '黎明俊', av: '俊', color: 'violet', board: '篇章听读', course: '第 1 课', sec: '听后改述', at: '昨天 18:37', dur: '1:12', done: true, err: ['声调'] },
    { s: '黄美玲', av: '玲', color: 'gold', board: '汉字认读', course: '第 1 课', sec: '跟读', at: '昨天 16:20', dur: '0:15', done: false, err: [] },
    { s: '阮氏兰', av: '兰', color: 'teal', board: '情景交际', course: '第 1 课', sec: '角色对话 · 双人', at: '2 天前', dur: '0:55', done: true, err: ['声调', '送气'] }
  ];

  const errTypes = ['声调', '送气', '语序', '汉越音', '词汇', '流利度'];

  const analytics = {
    sectionRates: [
      { k: '语音感知', v: 82, color: 'var(--teal)' },
      { k: '汉字认读', v: 91, color: 'var(--gold)' },
      { k: '词语听辨', v: 76, color: 'var(--violet)' },
      { k: '句子操练', v: 58, color: 'var(--blue)' },
      { k: '篇章听读', v: 44, color: 'var(--coral)' },
      { k: '情景交际', v: 37, color: 'var(--sage)' }
    ],
    errRank: [
      { k: '声调（三声 / 四声）', v: 41, n: 23 },
      { k: '把字句语序', v: 27, n: 15 },
      { k: '送气音 p / b', v: 18, n: 10 },
      { k: '汉越音干扰', v: 9, n: 5 },
      { k: '词汇搭配', v: 5, n: 3 }
    ],
    spoken: [
      { k: '跟读打分', times: 186, minutes: 152, color: 'var(--teal)' },
      { k: '影子跟读', times: 64, minutes: 118, color: 'var(--coral)' },
      { k: '听问即答', times: 92, minutes: 74, color: 'var(--blue)' },
      { k: '听后改述', times: 58, minutes: 96, color: 'var(--violet)' },
      { k: '角色对话', times: 41, minutes: 63, color: 'var(--sage)' },
      { k: '看图口述', times: 23, minutes: 38, color: 'var(--gold)' }
    ],
    students: [
      { n: '黎明俊', rate: 100, avg: 94, weak: '—' },
      { n: '陈光辉', rate: 90, avg: 88, weak: '语序' },
      { n: '阮氏兰', rate: 70, avg: 82, weak: '声调' },
      { n: '范秋荷', rate: 40, avg: 71, weak: '交际' },
      { n: '黄美玲', rate: 20, avg: 64, weak: '声调' }
    ]
  };

  const assets = [
    { n: '发展汉语·中级口语 第4课.pdf', t: 'PDF', size: '2.4 MB', at: '11-02', used: 2, thumb: 'c1' },
    { n: '第6课 面试 课件.pptx', t: 'PPT', size: '5.8 MB', at: '11-05', used: 1, thumb: 'c2' },
    { n: '示范音频 第1课 全文.mp3', t: 'AUDIO', size: '1.1 MB', at: '10-28', used: 3 },
    { n: '声调对比 四声练习.mp3', t: 'AUDIO', size: '820 KB', at: '10-26', used: 5 },
    { n: '城市与乡村 扫描版.pdf', t: 'PDF', size: '8.2 MB', at: '11-06', used: 0, scan: true },
    { n: '情景对话 食堂点餐.mp3', t: 'AUDIO', size: '640 KB', at: '11-01', used: 2 },
    { n: '第5课 生词表.xlsx', t: 'XLS', size: '46 KB', at: '11-06', used: 1 },
    { n: '汉越音对照表.pdf', t: 'PDF', size: '1.3 MB', at: '10-20', used: 4 }
  ];

  /* ------------------------------------------------ 八类口语形式 */

  const spokenForms = [
    {
      key: 'repeat', name: '跟读打分',
      how: '单句循环播放，逐句跟读；学生声调曲线与母语者叠在一起对比，标出声调、送气、连读的超差位置，不给总分。',
      where: '语音感知 · 汉字认读 · 词语听辨 · 句子操练',
      judge: '声调准确度与完整度'
    },
    {
      key: 'shadow', name: '影子跟读',
      how: '整段播放，延迟半句跟读，可切 0.8 倍速；不给文字稿，复盘时才显示分句断点与跟丢位置。',
      where: '篇章听读',
      judge: '完整度与断句位置是否合理'
    },
    {
      key: 'quick', name: '听问即答',
      how: '只听问题、不显示文字，5 秒内开口作答，答完再显示参考答法；第二遍重播计为提示，达标要扣提示分。',
      where: '句子操练 · 情景交际',
      judge: '回应是否切题、是否用上本课句式'
    },
    {
      key: 'picture', name: '看图口述',
      how: '给一张图或任务卡，准备 10 秒后连续说 30–60 秒，中途系统不打断、不提示。',
      where: '篇章听读 · 情景交际',
      judge: '时长与信息点覆盖数'
    },
    {
      key: 'retell', name: '听后改述',
      how: '听完 3–5 句用自己的话讲一遍，允许换词换语序，但不能照读原文；系统比对原段信息点是否保留。',
      where: '篇章听读 · 句子操练',
      judge: '信息点保留数与是否成句'
    },
    {
      key: 'role', name: '角色对话',
      how: '人机对话由系统逐轮追问；双人课堂任务由两名学生各持一方台词卡，关键词支架只给词不给句。',
      where: '情景交际',
      judge: '完成轮次与关键词使用情况'
    },
    {
      key: 'gap', name: '信息差任务',
      how: '两人各看一半信息（课程表、房间照片、周末安排），只能靠问答补全缺失项，界面上看不到对方内容。',
      where: '情景交际 · 专项工坊',
      judge: '是否通过提问拿到全部缺失项'
    },
    {
      key: 'chain', name: '口头接龙',
      how: '课堂小组：一人说词，下一人扩成短语，再下一人扩成句子，最后接成两句话；每轮限时 10 秒。',
      where: '句子操练 · 情景交际',
      judge: '是否接得上、是否语法完整'
    }
  ];

  /* 本课口语安排（第 1 课）——对应文档「六任务 × 口语形式」示例表 */
  const lessonPlan = [
    { task: '语音感知', form: '跟读打分', act: '跟读三组对比词', min: '约 1 分钟' },
    { task: '汉字认读', form: '跟读打分', act: '读五个生字并组词', min: '约 1 分钟' },
    { task: '词语听辨', form: '跟读打分', act: '跟读听句补词的原句', min: '约 1 分钟' },
    { task: '句子操练', form: '听问即答', act: '回答三个针对本课句式的问题', min: '约 2 分钟' },
    { task: '篇章听读', form: '影子跟读 + 听后改述', act: '跟读整段，再说一遍故事', min: '约 4 分钟' },
    { task: '情景交际', form: '角色对话 + 看图口述', act: '介绍自己画过的东西，至少三轮', min: '约 3 分钟' }
  ];

  /* 各类图标路径（供 JS 渲染复用） */
  const icons = {
    tone: 'M4 16c3-6 5-9 8-9s5 3 8 9',
    air: 'M3 12h11a3 3 0 1 0-3-3M3 17h8',
    zh: 'M5 5h14M12 5v14M8 19h8',
    vi: 'M4 6h16M4 12h10M4 18h13',
    word: 'M4 5v14M20 5v14M4 12h16',
    order: 'M4 7h10M4 12h7M4 17h13',
    book: 'M4 5h7v14H4zM13 5h7v14h-7z',
    mic: 'M12 4a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V7a3 3 0 0 1 3-3zM6 11a6 6 0 0 0 12 0M12 17v3',
    head: 'M4 14v-2a8 8 0 0 1 16 0v2M4 14v3a2 2 0 0 0 2 2h1v-5H6a2 2 0 0 0-2 2zM20 14v3a2 2 0 0 1-2 2h-1v-5h1a2 2 0 0 1 2 2z',
    chat: 'M4 5h16v11H9l-5 4z',
    chart: 'M4 19V9M10 19V5M16 19v-7M22 19H2',
    grid: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z'
  };

  return {
    student, courses, sections, spokenForms, lessonPlan,
    toneQuestion, aspirated, hanziPairs, hanziPick,
    wordFamily, confusing, cloze,
    sentencePick, buildSentence, corePatterns,
    passage, teacherNote,
    radar, wrongs, workshops,
    scenes, quiz, report, badges,
    teacher, teacherCourses, classes, classMembers,
    reviewRows, errTypes, analytics, assets, icons
  };
})();

/* ==========================================================================
   coursesContent —— 每门课独立的六任务内容
   需求：三篇示例课内容必须相互独立，课程卡片进入后看到的必须是本课内容。
   ========================================================================== */

APP.coursesContent = {
  /* ------------------------------------------------ 第 1 课 */
  l1: {
    focusTitle: '第一声高平调 · 「把」字句语序',
    focusTags: [
      ['第一声高平调', 'teal'], ['「把」字句语序', 'blue'],
      ['汉越音「画」hoạ', 'gold'], ['年龄 / 年纪搭配', 'violet']
    ],
    focusNote: '重点在声调稳定与「把」字句的处置语序。越南语常把处所放在动词前，这里需要刻意练习把宾语提前 —— 建议先做语音感知，再做句子操练。',
    audio: { label: '第 1 课 · 全文示范音频', dur: 38 },
    note: {
      teacher: '王雪', at: '2 天前', section: '语音感知 · 跟读调形', tag: '声调',
      text: '「妈」的第一声起音偏低，后半段掉下来了。可以对着音频再跟三遍，注意保持高平。'
    },
    voice: {
      tone: {
        meta: '单音节 · 同音异调组', dur: 7,
        options: [
          { key: 'A', tone: '第一声', hz: '书', py: 'shū', right: true, path: 'M6 9h48' },
          { key: 'B', tone: '第二声', hz: '熟', py: 'shú', right: false, path: 'M8 24 Q34 22 52 8' },
          { key: 'C', tone: '第三声', hz: '属', py: 'shǔ', right: false, path: 'M8 14 Q30 28 52 12' },
          { key: 'D', tone: '第四声', hz: '树', py: 'shù', right: false, path: 'M8 8 L52 24' }
        ],
        tip: '第一声是高平调，起音高、全程不降；第四声从高到低快速下降。',
        vi: 'Thanh 1 là cao - bằng, giữ nguyên độ cao. Thanh 4 đi từ cao xuống thấp rất nhanh.'
      },
      air: {
        meta: '对立音组 b / p', dur: 9,
        options: [
          { key: 'A', text: 'bào', hz: '报', air: '不送气', right: false },
          { key: 'B', text: 'pào', hz: '泡', air: '送气', right: true }
        ]
      },
      repeat: {
        word: '妈　mā', toneName: '标准调形 · 第一声（55）', badge: '高平',
        path: 'M12 18 C90 16 210 18 288 17',
        recLabel: '按住跟读', recTip: '最长 30 秒'
      }
    },
    hanzi: {
      pairs: [
        { hz: '画家', py: 'huàjiā' }, { hz: '孙女', py: 'sūnnǚ' },
        { hz: '年龄', py: 'niánlíng' }, { hz: '交换', py: 'jiāohuàn' },
        { hz: '皱纹', py: 'zhòuwén' }, { hz: '骄傲', py: 'jiāo’ào' }
      ],
      pick: {
        meta: 'zhòu — 皱纹的「皱」', dur: 5,
        options: [
          { key: 'A', hz: '皱', right: true }, { key: 'B', hz: '绉' },
          { key: 'C', hz: '骤' }, { key: 'D', hz: '宙' }
        ],
        vi: '「皱」汉越音 trứu，汉语读 zhòu；不要用汉越音直接推汉语声调。'
      },
      recLabel: '按住跟读本课生词', recTip: '画家 · 孙女 · 年龄 · 皱纹'
    },
    words: {
      family: {
        meta: '词族音频 · 连续播放', dur: 14,
        prompt: '选出全部属于「家庭成员」的词语（多选）',
        options: [
          { w: '孙女', right: true }, { w: '爷爷', right: true }, { w: '邻居', right: false },
          { w: '妈妈', right: true }, { w: '画家', right: false }, { w: '同学', right: false }
        ]
      },
      confusing: {
        meta: '替换播放 · 两个近义词', dur: 10,
        sentence: '她八十岁了，可是 ______ 还很小。',
        options: [
          { key: 'A', text: '年龄', right: false }, { key: 'B', text: '年纪', right: false },
          { key: 'C', text: '心态', right: true }, { key: 'D', text: '年代', right: false }
        ],
        tip: { text: '「年龄 / 年纪」指岁数，「年代」指时期，「心态」指心理状态。', em: '「年龄 / 年纪」chỉ tuổi tác; 「年代」chỉ thời kỳ.' }
      },
      cloze: {
        meta: '整句音频 · 有一处被连读', dur: 8,
        sentence: '爷爷把画挂在墙上，脸上露出了 ______ 的笑容。',
        options: [
          { key: 'A', text: '骄傲', right: true }, { key: 'B', text: '骄气', right: false },
          { key: 'C', text: '傲气', right: false }, { key: 'D', text: '骄慢', right: false }
        ],
        recLabel: '跟读整句'
      }
    },
    sentence: {
      pick: {
        meta: '单句音频', dur: 6,
        options: [
          { key: 'A', text: '爷爷站在墙前面看画', right: false },
          { key: 'B', text: '爷爷把画挂到了墙上', right: true },
          { key: 'C', text: '爷爷把墙上的画取下来', right: false }
        ]
      },
      build: {
        blocks: ['爷爷', '把', '那幅画', '挂', '在', '墙上', '了'],
        answer: ['爷爷', '把', '那幅画', '挂', '在', '墙上', '了'],
        tip: { text: '越南语常把处所放在动词前；汉语「把」字句必须把宾语提到动词前。', em: 'Tiếng Việt thường đặt nơi chốn trước động từ; câu chữ 把 phải đưa tân ngữ lên trước động từ.' }
      },
      order: {
        meta: '原句 + 移位句连播', dur: 9,
        options: [
          { key: 'A', text: '时间状语从动词前移到了句末', right: true },
          { key: 'B', text: '宾语位置变了', right: false },
          { key: 'C', text: '只是声音大小不同', right: false }
        ],
        a: '我昨天去了图书馆。',
        b: '我去了图书馆昨天。',
        note: '汉语时间状语通常在动词前；越南语可以后置，所以容易直译出错。'
      },
      quick: {
        meta: '三个问题 · 不放文字', dur: 8,
        recLabel: '按住回答（5 秒内开口）',
        answers: [
          '① 这幅画是谁画的？—— 是去年画的，爷爷画的。',
          '② 孙女把画怎么了？—— 她把爷爷的画改了几笔。',
          '③ 爷爷为什么笑？—— 因为孙女画得比他自由。'
        ]
      }
    },
    passage: {
      title: '画家和他的孙女',
      meta: '《画家和他的孙女》全文', dur: 42,
      sentences: [
        { t: '爷爷是一位画家，画了四十年的画。', d: 4 },
        { t: '他的孙女今年八岁，也喜欢画画。', d: 4 },
        { t: '有一天，孙女把爷爷的画改了几笔。', d: 5 },
        { t: '爷爷看了很久，没有生气，反而笑了。', d: 5 },
        { t: '他说：你画得比我自由。', d: 4 }
      ],
      judge: [
        { q: '爷爷画了三十年的画。', right: false, why: '原文是「四十年」。' },
        { q: '孙女改了爷爷的画，爷爷很生气。', right: false, why: '爷爷没有生气，反而笑了。' },
        { q: '爷爷认为孙女画得比自己自由。', right: true, why: '原文末句「你画得比我自由」。' }
      ],
      keywords: ['爷爷 · 画家', '孙女 8 岁', '改了几笔', '没有生气', '比我自由'],
      textHtml: '爷爷是一位<span class="mark">画家</span>，画了四十年的画。他的<span class="mark">孙女</span>今年八岁，也喜欢画画。有一天，孙女<span class="hl">把爷爷的画改了几笔</span>。爷爷看了很久，没有生气，反而笑了。他说：<span class="hl">你画得比我自由</span>。'
    },
    social: {
      name: '介绍你画过的东西', goal: '说清画的是什么、为什么画',
      role: '你：学生　对方：同学', kw: ['画的', '颜色', '因为', '感觉'], icon: '画',
      turns: [
        { who: 'other', text: '你平时喜欢画画吗？画过什么？' },
        { who: 'me', text: '我喜欢画画，画过一只猫。' },
        { who: 'other', text: '为什么画它？用了什么颜色？' },
        { who: 'me', hold: true }
      ],
      picture: { title: '介绍你画过的一幅画', meta: '准备 10 秒 · 连续说 30–60 秒 · 看信息点覆盖数' }
    }
  },

  /* ------------------------------------------------ 第 2 课 */
  l2: {
    focusTitle: '第四声下降 · 「是……的」强调句',
    focusTags: [
      ['第四声 51 调', 'teal'], ['「是……的」强调句', 'blue'],
      ['「年纪」搭配', 'gold'], ['语气停顿', 'violet']
    ],
    focusNote: '重点在第四声的干净下降与「是……的」句的信息焦点。越南语没有对应句式，容易把「是」丢掉，建议先做语音感知，再用句子操练巩固。',
    audio: { label: '第 2 课 · 全文示范音频', dur: 40 },
    note: {
      teacher: '王雪', at: '昨天', section: '语音感知 · 跟读调形', tag: '声调',
      text: '「是」的第四声下降不够干脆，尾音拖得太长。跟读时想象在果断地说「不」，从最高点直接落到最低点。'
    },
    voice: {
      tone: {
        meta: '单音节 · shi 的四声', dur: 7,
        options: [
          { key: 'A', tone: '第一声', hz: '诗', py: 'shī', right: false, path: 'M6 9h48' },
          { key: 'B', tone: '第二声', hz: '十', py: 'shí', right: false, path: 'M8 24 Q34 22 52 8' },
          { key: 'C', tone: '第三声', hz: '史', py: 'shǐ', right: false, path: 'M8 14 Q30 28 52 12' },
          { key: 'D', tone: '第四声', hz: '是', py: 'shì', right: true, path: 'M8 8 L52 24' }
        ],
        tip: '第四声从高到低快速下降，像果断地说「不」；第二声是上升调，不要混。',
        vi: 'Thanh 4 đi từ cao xuống thấp rất nhanh; thanh 2 là thanh đi lên, đừng nhầm.'
      },
      air: {
        meta: '对立音组 d / t', dur: 9,
        options: [
          { key: 'A', text: 'dàn', hz: '但', air: '不送气', right: false },
          { key: 'B', text: 'tàn', hz: '探', air: '送气', right: true }
        ]
      },
      repeat: {
        word: '是　shì', toneName: '标准调形 · 第四声（51）', badge: '全降',
        path: 'M12 14 L288 58',
        recLabel: '按住跟读', recTip: '最长 30 秒'
      }
    },
    hanzi: {
      pairs: [
        { hz: '年龄', py: 'niánlíng' }, { hz: '最好', py: 'zuìhǎo' },
        { hz: '阶段', py: 'jiēduàn' }, { hz: '优势', py: 'yōushì' },
        { hz: '羡慕', py: 'xiànmù' }, { hz: '年轻', py: 'niánqīng' }
      ],
      pick: {
        meta: 'xiàn — 羡慕的「羡」', dur: 5,
        options: [
          { key: 'A', hz: '羡', right: true }, { key: 'B', hz: '线' },
          { key: 'C', hz: '现' }, { key: 'D', hz: '限' }
        ],
        vi: '「羡」汉越音近 tiện，但汉语读 xiàn，注意声调不同。'
      },
      recLabel: '按住跟读本课生词', recTip: '年龄 · 阶段 · 优势 · 羡慕'
    },
    words: {
      family: {
        meta: '词族音频 · 连续播放', dur: 14,
        prompt: '选出全部属于「人生阶段」的词语（多选）',
        options: [
          { w: '童年', right: true }, { w: '青年', right: true }, { w: '中年', right: true },
          { w: '老年', right: true }, { w: '邻居', right: false }, { w: '公司', right: false }
        ]
      },
      confusing: {
        meta: '替换播放 · 两个近义词', dur: 10,
        sentence: '她才二十岁，______ 轻轻就当了老师。',
        options: [
          { key: 'A', text: '年龄', right: false }, { key: 'B', text: '年纪', right: true },
          { key: 'C', text: '岁数', right: false }, { key: 'D', text: '年代', right: false }
        ],
        tip: { text: '「年纪轻轻」是固定说法；「年龄」偏书面，「岁数」更口语。', em: '「年纪轻轻」là cách nói cố định; 「年龄」trang trọng hơn.' }
      },
      cloze: {
        meta: '整句音频 · 有一处被连读', dur: 8,
        sentence: '年轻人有年轻人的活力，老年人有老年人的 ______。',
        options: [
          { key: 'A', text: '智慧', right: true }, { key: 'B', text: '骄傲', right: false },
          { key: 'C', text: '皱纹', right: false }, { key: 'D', text: '阶段', right: false }
        ],
        recLabel: '跟读整句'
      }
    },
    sentence: {
      pick: {
        meta: '单句音频', dur: 6,
        options: [
          { key: 'A', text: '这本书是我去年买的', right: true },
          { key: 'B', text: '这本书我去年想买', right: false },
          { key: 'C', text: '这本书是别人送我的', right: false }
        ]
      },
      build: {
        blocks: ['这', '是', '我', '去年', '在', '河内', '买', '的'],
        answer: ['这', '是', '我', '去年', '在', '河内', '买', '的'],
        tip: { text: '「是……的」中间放时间、地点、方式，用来强调已经发生的事。', em: '「是……的」đặt thời gian, địa điểm, cách thức ở giữa để nhấn mạnh.' }
      },
      order: {
        meta: '原句 + 移位句连播', dur: 9,
        options: [
          { key: 'A', text: '强调的地点跑到了句末，句子不通', right: true },
          { key: 'B', text: '宾语位置变了', right: false },
          { key: 'C', text: '只是声音大小不同', right: false }
        ],
        a: '我是在河内学的中文。',
        b: '我学的中文是在河内。',
        note: '「是……的」要把被强调的时间、地点放在「是」和「的」中间。'
      },
      quick: {
        meta: '三个问题 · 不放文字', dur: 8,
        recLabel: '按住回答（5 秒内开口）',
        answers: [
          '① 你是哪一年来中国的？—— 我是去年来的。',
          '② 你是在哪儿学的中文？—— 我是在河内学的。',
          '③ 你最喜欢哪个年龄？—— 我觉得现在这个年龄最好。'
        ]
      }
    },
    passage: {
      title: '最好的年龄',
      meta: '《最好的年龄》全文', dur: 44,
      sentences: [
        { t: '二十岁有二十岁的好，四十岁有四十岁的好。', d: 5 },
        { t: '年轻人羡慕老年人的经验，老年人羡慕年轻人的精力。', d: 6 },
        { t: '其实，最好的年龄，就是你正在经历的年龄。', d: 5 },
        { t: '因为每个阶段都有别人拿不走的东西。', d: 5 },
        { t: '懂得珍惜现在，日子就会越过越有味道。', d: 5 }
      ],
      judge: [
        { q: '年轻人羡慕老年人的精力。', right: false, why: '原文相反：年轻人羡慕经验，老年人羡慕精力。' },
        { q: '最好的年龄是你正在经历的年龄。', right: true, why: '原文第三句。' },
        { q: '每个阶段都有别人拿不走的东西。', right: true, why: '原文第四句。' }
      ],
      keywords: ['二十岁 / 四十岁', '羡慕', '经验 · 精力', '最好', '珍惜现在'],
      textHtml: '二十岁有二十岁的<span class="mark">好</span>，四十岁有四十岁的好。年轻人羡慕老年人的<span class="mark">经验</span>，老年人羡慕年轻人的<span class="mark">精力</span>。其实，<span class="hl">最好的年龄，就是你正在经历的年龄</span>。因为每个阶段都有别人拿不走的东西。懂得珍惜现在，日子就会越过越有味道。'
    },
    social: {
      name: '聊聊你喜欢的年龄', goal: '说出你喜欢的年龄，并说明理由',
      role: '你：留学生　对方：中国朋友', kw: ['我觉得', '因为', '羡慕', '阶段'], icon: '龄',
      turns: [
        { who: 'other', text: '你觉得人生中最好的年龄是几岁？' },
        { who: 'me', text: '我觉得是二十岁，因为那时候最有精力。' },
        { who: 'other', text: '为什么这么说？你羡慕哪个年龄的人？' },
        { who: 'me', hold: true }
      ],
      picture: { title: '说说你最羡慕的一个年龄', meta: '准备 10 秒 · 连续说 30–60 秒 · 看信息点覆盖数' }
    }
  },

  /* ------------------------------------------------ 第 3 课 */
  l3: {
    focusTitle: '假设句「如果……就……」· 转折连接',
    focusTags: [
      ['如果……就……', 'teal'], ['虽然……但是……', 'blue'],
      ['语序：假设在前', 'violet'], ['第四声「换」', 'gold']
    ],
    focusNote: '重点在假设与转折的关联词搭配，以及分句顺序。越南语常把转折放后，汉语的「虽然……但是……」要成对出现。',
    audio: { label: '第 3 课 · 全文示范音频', dur: 43 },
    note: {
      teacher: '王雪', at: '3 天前', section: '句子操练 · 词块组句', tag: '语序',
      text: '「如果」和「就」被拆得太远，中间停了很久。建议把假设部分连起来读，再在「就」前稍作停顿。'
    },
    voice: {
      tone: {
        meta: '单音节 · huan 的四声', dur: 7,
        options: [
          { key: 'A', tone: '第一声', hz: '欢', py: 'huān', right: false, path: 'M6 9h48' },
          { key: 'B', tone: '第二声', hz: '还', py: 'huán', right: false, path: 'M8 24 Q34 22 52 8' },
          { key: 'C', tone: '第三声', hz: '缓', py: 'huǎn', right: false, path: 'M8 14 Q30 28 52 12' },
          { key: 'D', tone: '第四声', hz: '换', py: 'huàn', right: true, path: 'M8 8 L52 24' }
        ],
        tip: '「换」是第四声，从高到低；「还」是第二声，往上走。两个字听感差别很大。',
        vi: '「换」là thanh 4 đi xuống; 「还」là thanh 2 đi lên.'
      },
      air: {
        meta: '对立音组 g / k', dur: 9,
        options: [
          { key: 'A', text: 'gù', hz: '故', air: '不送气', right: false },
          { key: 'B', text: 'kù', hz: '裤', air: '送气', right: true }
        ]
      },
      repeat: {
        word: '换　huàn', toneName: '标准调形 · 第四声（51）', badge: '全降',
        path: 'M12 14 L288 58',
        recLabel: '按住跟读', recTip: '最长 30 秒'
      }
    },
    hanzi: {
      pairs: [
        { hz: '交换', py: 'jiāohuàn' }, { hz: '人生', py: 'rénshēng' },
        { hz: '假如', py: 'jiǎrú' }, { hz: '选择', py: 'xuǎnzé' },
        { hz: '经历', py: 'jīnglì' }, { hz: '后悔', py: 'hòuhuǐ' }
      ],
      pick: {
        meta: 'zé — 选择的「择」', dur: 5,
        options: [
          { key: 'A', hz: '择', right: true }, { key: 'B', hz: '泽' },
          { key: 'C', hz: '责' }, { key: 'D', hz: '则' }
        ],
        vi: '「择」汉越音 trạch，汉语读 zé；「则」也读 zé，注意字形差别。'
      },
      recLabel: '按住跟读本课生词', recTip: '交换 · 人生 · 选择 · 经历'
    },
    words: {
      family: {
        meta: '词族音频 · 连续播放', dur: 14,
        prompt: '选出全部属于「人生经历」的词语（多选）',
        options: [
          { w: '工作', right: true }, { w: '旅行', right: true }, { w: '恋爱', right: true },
          { w: '搬家', right: true }, { w: '邻居', right: false }, { w: '天气', right: false }
        ]
      },
      confusing: {
        meta: '替换播放 · 两个近义词', dur: 10,
        sentence: '______ 再给你一次机会，你会怎么做？',
        options: [
          { key: 'A', text: '虽然', right: false }, { key: 'B', text: '如果', right: true },
          { key: 'C', text: '但是', right: false }, { key: 'D', text: '因为', right: false }
        ],
        tip: { text: '「如果 / 假如」表示假设；「虽然」表让步，「因为」表原因。', em: '「如果 / 假如」biểu thị giả thiết; 「虽然」biểu thị nhượng bộ.' }
      },
      cloze: {
        meta: '整句音频 · 有一处被连读', dur: 8,
        sentence: '______ 我很有钱，我 ______ 会去环游世界。',
        options: [
          { key: 'A', text: '如果 / 就', right: true }, { key: 'B', text: '虽然 / 但是', right: false },
          { key: 'C', text: '因为 / 所以', right: false }
        ],
        recLabel: '跟读整句'
      }
    },
    sentence: {
      pick: {
        meta: '单句音频', dur: 6,
        options: [
          { key: 'A', text: '我放弃了他', right: false },
          { key: 'B', text: '他不会放弃', right: false },
          { key: 'C', text: '如果我是他，我不会放弃', right: true }
        ]
      },
      build: {
        blocks: ['如果', '我', '是', '他', '就', '不会', '放弃'],
        answer: ['如果', '我', '是', '他', '就', '不会', '放弃'],
        tip: { text: '假设句的顺序是「如果 + 条件，就 + 结果」，结果句不能省掉「就」。', em: 'Câu giả thiết: 「如果 + điều kiện, 就 + kết quả」.' }
      },
      order: {
        meta: '原句 + 移位句连播', dur: 9,
        options: [
          { key: 'A', text: '转折的两个分句被调换了，意思变了', right: true },
          { key: 'B', text: '宾语位置变了', right: false },
          { key: 'C', text: '只是声音大小不同', right: false }
        ],
        a: '虽然很难，但是我想试试。',
        b: '虽然我想试试，但是很难。',
        note: '「虽然……但是……」的前后分句不能随便调换，调换后语义重心会变。'
      },
      quick: {
        meta: '三个问题 · 不放文字', dur: 8,
        recLabel: '按住回答（5 秒内开口）',
        answers: [
          '① 如果能交换人生，你想和谁交换？—— 我想和一位旅行家交换。',
          '② 为什么？—— 因为我想去看看更大的世界。',
          '③ 你觉得交换人生好不好？—— 我觉得偶尔想象一下挺好，但还是做好自己最重要。'
        ]
      }
    },
    passage: {
      title: '交换人生',
      meta: '《交换人生》全文', dur: 46,
      sentences: [
        { t: '有一天，我在梦里和一个老人交换了人生。', d: 5 },
        { t: '醒来以后，我发现自己变成了八十岁。', d: 5 },
        { t: '虽然行动很慢，但是我看见了不一样的风景。', d: 6 },
        { t: '如果人生真的可以交换，我还是想做好自己。', d: 5 },
        { t: '因为每一步经历，都长成了现在的我。', d: 5 }
      ],
      judge: [
        { q: '梦里我和一个孩子交换了人生。', right: false, why: '原文是和一个老人交换。' },
        { q: '变成八十岁以后，我行动很慢。', right: true, why: '原文第三句「虽然行动很慢」。' },
        { q: '如果人生可以交换，我还是想做好自己。', right: true, why: '原文第四句。' }
      ],
      keywords: ['梦里 · 交换', '八十岁', '行动很慢', '不一样的风景', '做好自己'],
      textHtml: '有一天，我在梦里和一个<span class="mark">老人</span>交换了人生。醒来以后，我发现自己变成了<span class="mark">八十岁</span>。<span class="hl">虽然行动很慢，但是我看见了不一样的风景</span>。如果人生真的可以交换，<span class="hl">我还是想做好自己</span>。因为每一步经历，都长成了现在的我。'
    },
    social: {
      name: '想象另一种人生', goal: '假设交换人生，说出选择和理由',
      role: '你：学生　对方：同学', kw: ['如果', '交换', '因为', '虽然'], icon: '换',
      turns: [
        { who: 'other', text: '如果能和一个人交换人生，你想和谁交换？' },
        { who: 'me', text: '我想和一位旅行家交换，因为他去过很多地方。' },
        { who: 'other', text: '可是那样你就要离开现在的生活，你愿意吗？' },
        { who: 'me', hold: true }
      ],
      picture: { title: '如果你能交换人生，你会选择谁？', meta: '准备 10 秒 · 连续说 30–60 秒 · 看信息点覆盖数' }
    }
  },


};

/* ==========================================================================
   progress —— 学习进度（localStorage，按课程 / 任务隔离）
   任务是否完成由各任务的达标项决定，不再共用一个全局开关。
   ========================================================================== */

APP.progress = (function () {
  const TASKS = ['voice', 'hanzi', 'words', 'sentence', 'passage', 'social'];

  /* 本地进度按登录用户隔离：真实用户 u<id>，未登录演示态 demo */
  function uid() {
    var u = window.APP && APP.auth && APP.auth.current;
    return u ? ('u' + u.id) : 'demo';
  }
  function KEY() { return 'tingshuo.progress.v3.' + uid(); }
  function CURRENT() { return 'tingshuo.current.v3.' + uid(); }

  /* 演示初始进度：第 1 课 3 项、第 2 课 2 项、第 4 课 2 项已完成 */
  const SEED = {
    l1: {
      voice: { tone: 1, air: 1, record: 1 },
      hanzi: { flip: 1, pick: 1, record: 1 },
      words: { family: 1, confusing: 1, cloze: 1, record: 1 }
    },
    l2: {
      voice: { tone: 1, air: 1, record: 1 },
      hanzi: { flip: 1, pick: 1, record: 1 }
    },
    c1: {
      voice: { tone: 1, air: 1, record: 1 },
      hanzi: { flip: 1, pick: 1, record: 1 }
    }
  };

  let cache = null;

  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  function seedAll() {
    /* 真实登录用户不继承演示进度，避免把示例成绩当作真实学习记录 */
    if (uid() !== 'demo') return {};
    const d = {};
    Object.keys(SEED).forEach(function (id) {
      d[id] = {};
      Object.keys(SEED[id]).forEach(function (k) {
        d[id][k] = { done: true, stars: 0, items: clone(SEED[id][k]) };
      });
    });
    return d;
  }

  function load() {
    if (cache) return cache;
    try {
      const raw = window.localStorage.getItem(KEY());
      cache = raw ? JSON.parse(raw) : seedAll();
    } catch (e) {
      cache = seedAll();
    }
    return cache;
  }

  function save() {
    try { window.localStorage.setItem(KEY(), JSON.stringify(cache)); } catch (e) { /* file:// 或隐私模式 */ }
  }

  function task(id, key) {
    const d = load();
    d[id] = d[id] || {};
    const t = d[id][key] || { done: false, stars: 0, items: {} };
    t.items = t.items || {};
    d[id][key] = t;
    return t;
  }

  function setItem(id, key, item, ok) {
    const t = task(id, key);
    t.items[item] = ok ? 1 : 0;
    save();
  }

  function setStars(id, key, v) {
    const t = task(id, key);
    t.stars = v;
    if (v > 0) t.items.stars = 1;
    save();
  }

  function setDone(id, key, ok) {
    task(id, key).done = !!ok;
    save();
  }

  function doneCount(id) {
    return TASKS.filter(function (k) { return task(id, k).done; }).length;
  }

  function totalDone() {
    return APP.data.courses.reduce(function (n, c) { return n + doneCount(c.id); }, 0);
  }

  function resetCourse(id) {
    const d = load();
    delete d[id];
    save();
  }

  function resetTask(id, key) {
    const d = load();
    d[id] = d[id] || {};
    d[id][key] = { done: false, stars: 0, items: {} };
    save();
  }

  function current() {
    try { return window.localStorage.getItem(CURRENT()) || 'l1'; } catch (e) { return 'l1'; }
  }

  function setCurrent(id) {
    try { window.localStorage.setItem(CURRENT(), id); } catch (e) { /* ignore */ }
  }

  return {
    TASKS: TASKS, task: task, setItem: setItem, setStars: setStars, setDone: setDone,
    doneCount: doneCount, totalDone: totalDone, resetCourse: resetCourse, resetTask: resetTask,
    current: current, setCurrent: setCurrent
  };
})();

/* ==========================================================================
   course —— 当前课程解析与进度快捷方法
   ========================================================================== */

APP.course = {
  get: function (id) {
    const q = new window.URLSearchParams(window.location.search).get('id');
    const requested = id || q;
    if (requested) {
      return APP.data.courses.filter(function (c) { return c.id === requested; })[0] || null;
    }
    const current = APP.progress.current();
    return APP.data.courses.filter(function (c) { return c.id === current; })[0] ||
      APP.data.courses[0] || null;
  },
  content: function (c) {
    return c && APP.coursesContent[c.id] ? APP.coursesContent[c.id] : null;
  },
  progress: function (id) {
    const done = APP.progress.doneCount(id);
    return {
      done: done, total: 6, pct: Math.round((done / 6) * 100),
      doneState: done >= 6, doing: done > 0 && done < 6
    };
  },
  href: function (page, id, hash) {
    return page + '?id=' + encodeURIComponent(id) + (hash ? '#' + hash : '');
  },
  setCurrent: function (id) { APP.progress.setCurrent(id); }
};

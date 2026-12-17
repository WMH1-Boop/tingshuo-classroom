# -*- coding: utf-8 -*-
"""按 3.0 文档改 lesson.html：六任务 + 三类题型调整 + 新增情景交际面板。"""
import io

P = r"D:\2027年挑战杯\短距专利\chinese-listening-class\student\lesson.html"
t = io.open(P, encoding="utf-8").read()

# ---------------------------------------------------------------- 1) 第 6 个 tab
old_tab = '<button class="tab" data-tab="passage"><span class="tab__no">05</span>篇章听读</button>'
new_tab = ('<button class="tab" data-tab="passage"><span class="tab__no">05</span>篇章听读</button>\n'
           '        <button class="tab" data-tab="social"><span class="tab__no">06</span>情景交际</button>')
assert old_tab in t, "tab 未找到"
t = t.replace(old_tab, new_tab)

# ---------------------------------------------------------------- 2) 词语听辨（三块重写）
AUDIO_MINI = '''<div class="audio" data-dur="{dur}" style="margin-bottom:14px">
                <button class="audio__play" aria-label="播放音频">
                  <svg class="i-play" viewBox="0 0 24 24" width="16" height="16"><path d="M8 5.5v13l11-6.5z"
                    fill="currentColor" stroke="none"/></svg>
                  <svg class="i-pause" viewBox="0 0 24 24" width="16" height="16"><path d="M8 5h3v14H8zM13 5h3v14h-3z"
                    fill="currentColor" stroke="none"/></svg>
                </button>
                <div class="audio__main">
                  <div class="audio__meta"><span>{label}</span></div>
                  <div class="wave"></div>
                  <div class="audio__time"><span class="t-now">00:00</span><span class="t-all">{all}</span></div>
                </div>
              </div>'''

words_panel = '''          <!-- ==================== 词语听辨 ==================== -->
          <div class="panel task-panel hidden" data-panel="words">
            <div class="task-block">
              <div class="task-head">
                <span class="task-no">01</span>
                <div>
                  <div class="task-title">听词归类</div>
                  <div class="task-hint">连续播放 6–8 个生词，边听边把同类词拖进同一个词族框；<b>播完才显示词形</b>，错了可以重听。</div>
                </div>
              </div>
              ''' + AUDIO_MINI.format(dur=14, label='词族音频 · 连续播放', all='00:14') + '''
              <div id="wfGate" style="border-radius:14px;padding:22px;text-align:center;background:rgba(15,26,38,.03);border:1px dashed var(--line-strong)">
                <div class="t-s t-bold">词形在音频之后显示</div>
                <p class="t-xs t-dim" style="margin-top:6px">先只听不看，避免以读代听</p>
                <button class="btn btn--sm btn--primary" style="margin-top:10px" data-wf-reveal>听完了，显示词形</button>
              </div>
              <div id="wfBox" class="hidden">
                <div class="row row--wrap" style="gap:8px" data-multiselect>
                  <button class="chip" data-ans="1">孙女</button>
                  <button class="chip" data-ans="1">爷爷</button>
                  <button class="chip" data-ans="0">邻居</button>
                  <button class="chip" data-ans="1">妈妈</button>
                  <button class="chip" data-ans="0">画家</button>
                  <button class="chip" data-ans="0">同学</button>
                </div>
                <div class="row" style="margin-top:14px;gap:10px">
                  <button class="btn btn--sm btn--primary" data-check-ms>检查归类</button>
                  <span class="t-xs t-faint" data-ms-result>已选 0 项</span>
                </div>
              </div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">02</span>
                <div>
                  <div class="task-title">近义 / 易混词听辨</div>
                  <div class="task-hint">同一语境替换播放两个近义词，选出<b>课文实际使用</b>的那一个。</div>
                </div>
              </div>
              ''' + AUDIO_MINI.format(dur=10, label='替换播放 · 两个近义词', all='00:10') + '''
              <p class="t-m t-med" style="margin-bottom:12px">她八十岁了，可是 ______ 还很小。</p>
              <div class="opt-grid opt-grid--4" data-quiz data-mode="instant">
                <button class="opt" data-right="0"><span class="opt__key">A</span>年龄</button>
                <button class="opt" data-right="0"><span class="opt__key">B</span>年纪</button>
                <button class="opt" data-right="1"><span class="opt__key">C</span>心态</button>
                <button class="opt" data-right="0"><span class="opt__key">D</span>年代</button>
              </div>
              <div class="vi-tip" style="margin-top:14px">
                <span class="vi-tip__flag">VI</span>
                <div class="vi-tip__text">
                  「年龄 / 年纪」指岁数，「年纪」更口语；「年代」指时期。
                  <em>「年龄 / 年纪」chỉ tuổi tác; 「年代」chỉ thời kỳ.</em>
                </div>
              </div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">03</span>
                <div>
                  <div class="task-title">听句补词</div>
                  <div class="task-hint">先听完整句，选出被弱读或连读掉的词，然后跟读整句。</div>
                </div>
              </div>
              ''' + AUDIO_MINI.format(dur=8, label='整句音频 · 有一处被连读', all='00:08') + '''
              <p class="t-m t-med" style="margin-bottom:12px">
                爷爷把画挂在墙上，脸上露出了 ______ 的笑容。
              </p>
              <div class="opt-grid opt-grid--4" data-quiz data-mode="instant">
                <button class="opt" data-right="1"><span class="opt__key">A</span>骄傲</button>
                <button class="opt" data-right="0"><span class="opt__key">B</span>骄气</button>
                <button class="opt" data-right="0"><span class="opt__key">C</span>傲气</button>
                <button class="opt" data-right="0"><span class="opt__key">D</span>骄慢</button>
              </div>
              <div class="row" style="margin-top:16px">
                <button class="rec" data-rec>
                  <span class="rec__dot"></span>
                  <span class="rec__label">跟读整句</span>
                </button>
              </div>
            </div>
          </div>

'''

s_words = t.find('          <!-- ==================== 词语听辨 ==================== -->')
e_words = t.find('          <!-- ==================== 句子操练 ==================== -->')
assert s_words > 0 and e_words > s_words
t = t[:s_words] + words_panel + t[e_words:]

# ---------------------------------------------------------------- 3) 句子操练（重排题型）
s_sent = t.find('          <!-- ==================== 句子操练 ==================== -->')
e_sent = t.find('          <!-- ==================== 篇章听读 ==================== -->')
assert s_sent > 0 and e_sent > s_sent

sent_panel = '''          <!-- ==================== 句子操练 ==================== -->
          <div class="panel task-panel hidden" data-panel="sentence">
            <div class="task-block">
              <div class="task-head">
                <span class="task-no">01</span>
                <div>
                  <div class="task-title">听句选义</div>
                  <div class="task-hint">同一句式三种意思，选出你听到的那一种。</div>
                </div>
              </div>
              ''' + AUDIO_MINI.format(dur=6, label='单句音频', all='00:06') + '''
              <div class="stack-s" data-quiz data-mode="instant">
                <button class="opt" data-right="0"><span class="opt__key">A</span>爷爷站在墙前面看画</button>
                <button class="opt" data-right="1"><span class="opt__key">B</span>爷爷把画挂到了墙上</button>
                <button class="opt" data-right="0"><span class="opt__key">C</span>爷爷把墙上的画取下来</button>
              </div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">02</span>
                <div>
                  <div class="task-title">词块组句</div>
                  <div class="task-hint">拖动词块成句，注意<b>定语状语的位置</b>。「把」字句要把宾语放到动词前面。</div>
                </div>
              </div>

              <div data-builder data-answer="爷爷,把,那幅画,挂,在,墙上,了">
                <div class="blocks" data-slot style="margin-bottom:12px;min-height:56px"></div>
                <div class="blocks" data-src style="background:transparent;border-color:transparent;padding-left:0">
                  <button class="block" data-i="1" data-w="爷爷">爷爷</button>
                  <button class="block" data-i="2" data-w="把">把</button>
                  <button class="block" data-i="3" data-w="那幅画">那幅画</button>
                  <button class="block" data-i="4" data-w="挂">挂</button>
                  <button class="block" data-i="5" data-w="在">在</button>
                  <button class="block" data-i="6" data-w="墙上">墙上</button>
                  <button class="block" data-i="7" data-w="了">了</button>
                </div>
                <div class="row" style="margin-top:14px;gap:10px">
                  <button class="btn btn--sm btn--primary" data-check-build>检查语序</button>
                  <button class="btn btn--sm btn--quiet" data-reset-build>重排</button>
                  <span class="t-xs t-faint" data-build-result></span>
                </div>
              </div>

              <div class="vi-tip" style="margin-top:16px">
                <span class="vi-tip__flag">VI</span>
                <div class="vi-tip__text">
                  越南语常把处所放在动词前；汉语「把」字句必须把宾语提到动词前。
                  <em>Tiếng Việt thường đặt nơi chốn trước động từ; câu chữ 把 phải đưa tân ngữ lên trước động từ.</em>
                </div>
              </div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">03</span>
                <div>
                  <div class="task-title">语序对比听辨</div>
                  <div class="task-hint">一个移位句与原句连播，判断两句的差别在哪 —— 这是越南学生最常错的地方。</div>
                </div>
              </div>
              ''' + AUDIO_MINI.format(dur=9, label='原句 + 移位句连播', all='00:09') + '''
              <div class="stack-s" data-quiz data-mode="instant">
                <button class="opt" data-right="1"><span class="opt__key">A</span>时间状语从动词前移到了句末</button>
                <button class="opt" data-right="0"><span class="opt__key">B</span>宾语位置变了</button>
                <button class="opt" data-right="0"><span class="opt__key">C</span>只是声音大小不同</button>
              </div>
              <div class="fold" style="margin-top:14px">
                <button class="fold__head">
                  看两句原文（听完再展开）
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9.5 12 15l6-5.5"/></svg>
                </button>
                <div class="fold__body"><div class="fold__inner"><div class="fold__pad">
                  原句：我昨天去了图书馆。<br>
                  移位句：我去了图书馆昨天。
                  <div class="t-xs t-faint" style="margin-top:8px">汉语时间状语通常在动词前；越南语可以后置，所以容易直译出错。</div>
                </div></div></div>
              </div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">04</span>
                <div>
                  <div class="task-title">听问即答</div>
                  <div class="task-hint">只听问题、不显示文字，<b>5 秒内开口作答</b>，答完再显示参考答法。</div>
                </div>
              </div>
              ''' + AUDIO_MINI.format(dur=8, label='三个问题 · 不放文字', all='00:08') + '''
              <div class="row row--between" style="flex-wrap:wrap;gap:12px">
                <button class="rec" data-rec data-max="20">
                  <span class="rec__dot"></span>
                  <span class="rec__label">按住回答（5 秒内开口）</span>
                </button>
                <span class="t-xs t-faint">第二遍重播计为提示 · 达标扣提示分</span>
              </div>
              <div class="fold" style="margin-top:14px">
                <button class="fold__head">
                  答完再看参考答法
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9.5 12 15l6-5.5"/></svg>
                </button>
                <div class="fold__body"><div class="fold__inner"><div class="fold__pad">
                  ① 这幅画是谁画的？—— 是去年画的，爷爷画的。<br>
                  ② 孙女把画怎么了？—— 她把爷爷的画改了几笔。<br>
                  ③ 爷爷为什么笑？—— 因为孙女画得比他自由。
                </div></div></div>
              </div>
            </div>
          </div>

'''
t = t[:s_sent] + sent_panel + t[e_sent:]

# ---------------------------------------------------------------- 4) 篇章听读（顺序调整 + 新增影子跟读）
s_pass = t.find('          <!-- ==================== 篇章听读 ==================== -->')
e_pass = t.find('        </div>\n\n        <!-- 侧栏 -->')
assert s_pass > 0 and e_pass > s_pass

pass_panel = '''          <!-- ==================== 篇章听读 ==================== -->
          <div class="panel task-panel hidden" data-panel="passage">
            <div class="task-block">
              <div class="task-head">
                <span class="task-no">01</span>
                <div>
                  <div class="task-title">整篇音频 + 分句回放</div>
                  <div class="task-hint">先完整听一遍，再逐句回放听不懂的地方。</div>
                </div>
              </div>
              <div class="audio" data-dur="42">
                <button class="audio__play" aria-label="播放整篇">
                  <svg class="i-play" viewBox="0 0 24 24" width="16" height="16"><path d="M8 5.5v13l11-6.5z"
                    fill="currentColor" stroke="none"/></svg>
                  <svg class="i-pause" viewBox="0 0 24 24" width="16" height="16"><path d="M8 5h3v14H8zM13 5h3v14h-3z"
                    fill="currentColor" stroke="none"/></svg>
                </button>
                <div class="audio__main">
                  <div class="audio__meta"><span>《画家和他的孙女》全文</span></div>
                  <div class="wave"></div>
                  <div class="audio__time"><span class="t-now">00:00</span><span class="t-all">00:42</span></div>
                </div>
                <div class="audio__tools"><button class="tool" data-act="slow">慢速</button></div>
              </div>

              <div class="stack-xs" style="margin-top:12px" id="sentList"></div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">02</span>
                <div>
                  <div class="task-title">听力判断</div>
                  <div class="task-hint">根据音频判断对错。三题全对后，最后的全文对照才会解锁。</div>
                </div>
              </div>
              <div class="stack-s" id="judgeList"></div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">03</span>
                <div>
                  <div class="task-title">影子跟读</div>
                  <div class="task-hint">整段播放，<b>延迟半句跟读</b>，可切 0.8 倍速；这里不给文字稿，复盘时才看断点。</div>
                </div>
              </div>
              <div class="audio" data-dur="42" data-speed="slow">
                <button class="audio__play" aria-label="播放整段">
                  <svg class="i-play" viewBox="0 0 24 24" width="16" height="16"><path d="M8 5.5v13l11-6.5z"
                    fill="currentColor" stroke="none"/></svg>
                  <svg class="i-pause" viewBox="0 0 24 24" width="16" height="16"><path d="M8 5h3v14H8zM13 5h3v14h-3z"
                    fill="currentColor" stroke="none"/></svg>
                </button>
                <div class="audio__main">
                  <div class="audio__meta"><span>整段音频 · 影子跟读</span>
                    <span class="pill pill--mute" style="height:18px;font-size:10px">无文字稿</span></div>
                  <div class="wave"></div>
                  <div class="audio__time"><span class="t-now">00:00</span><span class="t-all">00:42</span></div>
                </div>
                <div class="audio__tools">
                  <button class="tool is-on" data-act="slow">0.8 倍速</button>
                </div>
              </div>
              <div class="row row--between" style="margin-top:14px">
                <button class="rec" data-rec data-max="60">
                  <span class="rec__dot"></span>
                  <span class="rec__label">跟着播，延迟半句说</span>
                </button>
                <span class="t-xs t-faint">复盘时显示分句断点与跟丢位置</span>
              </div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">04</span>
                <div>
                  <div class="task-title">听后改述</div>
                  <div class="task-hint">听完用自己的话讲一遍，<b>允许换词换语序，但不能照读原文</b>。</div>
                </div>
              </div>
              <div class="row row--wrap" style="gap:6px;margin-bottom:14px">
                <span class="pill pill--mute">爷爷 · 画家</span>
                <span class="pill pill--mute">孙女 8 岁</span>
                <span class="pill pill--mute">改了几笔</span>
                <span class="pill pill--mute">没有生气</span>
                <span class="pill pill--mute">比我自由</span>
              </div>
              <div class="row row--between">
                <button class="rec" data-rec data-max="30">
                  <span class="rec__dot"></span>
                  <span class="rec__label">按住改述</span>
                </button>
                <span class="t-xs t-faint">看信息点保留数与是否成句</span>
              </div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">05</span>
                <div>
                  <div class="task-title">全文文本对照</div>
                  <div class="task-hint">全部口语任务做完才解锁 —— 先听再说，最后才看。</div>
                </div>
              </div>
              <div id="textLocked" style="border-radius:14px;padding:26px;text-align:center;background:rgba(15,26,38,.03);border:1px dashed var(--line-strong)">
                <div class="empty__icon" style="margin:0 auto 10px">
                  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7"
                       stroke-linecap="round"><rect x="4" y="10" width="16" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>
                </div>
                <div class="t-s t-bold">全文对照已锁定</div>
                <p class="t-xs t-dim" style="margin-top:6px">完成判断题与两段录音后自动解锁</p>
                <button class="btn btn--sm btn--primary" style="margin-top:12px" data-unlock>我已说完，直接解锁</button>
              </div>
              <div id="textBox" class="hidden">
                <p class="passage">
                  爷爷是一位<span class="mark">画家</span>，画了四十年的画。他的<span class="mark">孙女</span>今年八岁，也喜欢画画。
                  有一天，孙女<span class="hl">把爷爷的画改了几笔</span>。爷爷看了很久，没有生气，反而笑了。
                  他说：<span class="hl">你画得比我自由</span>。
                </p>
              </div>
            </div>
          </div>

          <!-- ==================== 情景交际（第 6 任务）==================== -->
          <div class="panel task-panel hidden" data-panel="social">
            <div class="task-block">
              <div class="task-head">
                <span class="task-no">01</span>
                <div>
                  <div class="task-title">本课交际任务卡</div>
                  <div class="task-hint">只给关键词支架、不给完整句子；按课文情节设若干轮，每轮都要开口。</div>
                </div>
              </div>
              <div class="grid grid--2" style="gap:10px;margin-bottom:14px">
                <div class="edit-row"><span class="pill pill--sage">场景</span>
                  <span class="edit-row__text">介绍你画过的东西</span></div>
                <div class="edit-row"><span class="pill pill--sage">任务目标</span>
                  <span class="edit-row__text">说清画的是什么、为什么画</span></div>
                <div class="edit-row"><span class="pill pill--sage">角色</span>
                  <span class="edit-row__text">你：学生　对方：同学</span></div>
                <div class="edit-row"><span class="pill pill--sage">关键词支架</span>
                  <span class="edit-row__text">画的 / 颜色 / 因为 / 感觉</span></div>
              </div>
              <div class="row row--wrap" style="gap:8px;align-items:center">
                <span class="t-xs t-faint">模式</span>
                <div class="seg" data-mode-seg>
                  <button class="seg__item is-on" data-mode="ai">人机对话</button>
                  <button class="seg__item" data-mode="pair">双人课堂任务</button>
                </div>
                <span class="spacer"></span>
                <a class="btn btn--sm" href="speaking.html">进入完整练习</a>
              </div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">02</span>
                <div>
                  <div class="task-title">逐轮应答</div>
                  <div class="task-hint">系统逐轮追问，每轮都要开口；这是「角色对话」形式。</div>
                </div>
              </div>
              <div class="dialogue" style="margin-bottom:16px">
                <div class="turn">
                  <div class="avatar avatar--blue avatar--s">对</div>
                  <div>
                    <div class="turn__bubble">你平时喜欢画画吗？画过什么？</div>
                    <div class="turn__meta">系统角色 · 第 1 轮</div>
                  </div>
                </div>
                <div class="turn turn--me">
                  <div>
                    <div class="turn__bubble">我喜欢画画，画过一只猫。</div>
                    <div class="turn__meta">你</div>
                  </div>
                </div>
                <div class="turn">
                  <div class="avatar avatar--blue avatar--s">对</div>
                  <div>
                    <div class="turn__bubble">为什么画它？用了什么颜色？</div>
                    <div class="turn__meta">系统角色 · 第 2 轮</div>
                  </div>
                </div>
                <div class="turn turn--me">
                  <div>
                    <div class="turn__bubble" style="background:rgba(255,255,255,.4);border:1px dashed var(--line-strong);color:var(--ink-3)">
                      轮到你了 —— 按住下面的按钮回答
                    </div>
                    <div class="turn__meta">你的回合 · 至少三轮</div>
                  </div>
                </div>
              </div>
              <div class="row row--between" style="flex-wrap:wrap;gap:12px">
                <button class="rec" data-rec data-max="60">
                  <span class="rec__dot"></span>
                  <span class="rec__label">按住应答</span>
                </button>
                <div class="row" style="gap:8px">
                  <span class="t-xs t-faint">结束后自评</span>
                  <div class="stars" data-stars id="socialStars"></div>
                </div>
              </div>
            </div>

            <div class="task-block">
              <div class="task-head">
                <span class="task-no">03</span>
                <div>
                  <div class="task-title">看图口述</div>
                  <div class="task-hint">准备 10 秒后连续说 30–60 秒，中途不打断、不提示。</div>
                </div>
              </div>
              <div class="card" style="padding:14px;background:rgba(255,255,255,.5)">
                <div class="row" style="gap:14px;align-items:center">
                  <div style="width:96px;height:72px;border-radius:12px;flex:none;
                       background:linear-gradient(140deg,#dcc9ab,#a8c9bf);display:grid;place-items:center;
                       color:#3c4a52;font-size:11px">任务卡图片</div>
                  <div style="flex:1;min-width:0">
                    <div class="t-s t-bold">介绍你画过的一幅画</div>
                    <div class="t-xs t-dim" style="margin-top:4px">准备 10 秒 · 连续说 30–60 秒 · 看信息点覆盖数</div>
                  </div>
                </div>
                <div class="row" style="margin-top:14px">
                  <button class="rec" data-rec data-max="60">
                    <span class="rec__dot"></span>
                    <span class="rec__label">开始口述</span>
                  </button>
                </div>
              </div>
            </div>
          </div>

'''

t = t[:s_pass] + pass_panel + t[e_pass:]

io.open(P, "w", encoding="utf-8").write(t)
print("lesson.html 面板已重写，长度:", len(t))

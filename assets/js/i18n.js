/* ==========================================================================
   i18n.js —— 中文 / 越南语界面切换
   规则（与产品定位一致）：
     · 越南语只翻译「界面框架」：导航、按钮、字段、状态、说明
     · 题目、课文、录音内容等教学文本保持中文，不做整段翻译
   机制：按中文原文查词典做文本节点替换，未命中则保持中文，
        因此不需要给每个元素加 data-i18n 属性。
   ========================================================================== */

window.APP = window.APP || {};

APP.i18n = (function () {
  const KEY = 'tingstuo.lang';
  const ZH = 'zh';
  const VI = 'vi';

  /* ---------------- 词典（界面文案） ---------------- */
  const DICT = {
    /* 导航与角色 */
    '学习首页': 'Trang học tập',
    '单元听说课堂': 'Lớp nghe nói',
    '专项纠偏工坊': 'Xưởng sửa lỗi',
    '情景交际任务': 'Nhiệm vụ giao tiếp',
    '学习测评': 'Kiểm tra đánh giá',
    '工作台': 'Bảng điều khiển',
    '课程管理': 'Quản lý khóa học',
    '班级管理': 'Quản lý lớp',
    '录音批阅': 'Chấm bài ghi âm',
    '学习数据报表': 'Báo cáo dữ liệu',
    '素材库': 'Kho tư liệu',
    '切换身份': 'Đổi vai trò',
    '退出登录': 'Đăng xuất',
    '学习': 'Học tập',
    '教学': 'Giảng dạy',
    '学生端': 'Học viên',
    '教师端': 'Giáo viên',
    '学生': 'Học viên',
    '教师': 'Giáo viên',
    '入口': 'Trang đầu',
    '返回入口': 'Về trang đầu',
    '使用说明': 'Hướng dẫn',
    '帮助': 'Trợ giúp',
    '消息': 'Tin nhắn',

    /* 通用动作 */
    '查看评语': 'Xem nhận xét',
    '测评报告': 'Báo cáo đánh giá',
    '继续第 1 课': 'Tiếp bài 1',
    '开始练习': 'Bắt đầu luyện',
    '再练一次': 'Luyện lại',
    '继续练习': 'Tiếp tục luyện',
    '进入本课': 'Vào bài này',
    '单元小测': 'Kiểm tra bài',
    '进入课堂': 'Vào lớp',
    '进入工作台': 'Vào bảng điều khiển',
    '查看': 'Xem',
    '查看报告': 'Xem báo cáo',
    '查看学生': 'Xem học viên',
    '详情': 'Chi tiết',
    '继续': 'Tiếp tục',
    '开始': 'Bắt đầu',
    '保存': 'Lưu',
    '保存草稿': 'Lưu bản nháp',
    '取消': 'Hủy',
    '确认': 'Xác nhận',
    '关闭': 'Đóng',
    '删除': 'Xóa',
    '编辑': 'Sửa',
    '预览': 'Xem trước',
    '复制': 'Sao chép',
    '复用': 'Dùng lại',
    '下架': 'Gỡ xuống',
    '重新发布': 'Phát hành lại',
    '发布课程': 'Phát hành khóa học',
    '仍然发布': 'Vẫn phát hành',
    '返回补齐': 'Về bổ sung',
    '上传素材': 'Tải tư liệu lên',
    '上传并替换': 'Tải lên và thay thế',
    '导出报表': 'Xuất báo cáo',
    '批量导出录音': 'Xuất hàng loạt ghi âm',
    '开始导出': 'Bắt đầu xuất',
    '新建课程': 'Tạo khóa học',
    '新建班级': 'Tạo lớp',
    '添加学生': 'Thêm học viên',
    '移除': 'Gỡ bỏ',
    '批量分配课程': 'Phân công khóa học',
    '分配课程': 'Phân khóa học',
    '确认分配': 'Xác nhận phân công',
    '绑定课程': 'Gắn khóa học',
    '重置加入码': 'Đặt lại mã lớp',
    '搜索': 'Tìm kiếm',
    '全部': 'Tất cả',
    '去工坊': 'Đến xưởng lỗi',
    '去纠偏': 'Đi sửa lỗi',
    '去错题营': 'Đến kho câu sai',
    '去批阅': 'Đi chấm bài',
    '去课程管理': 'Đến quản lý khóa học',
    '补录': 'Bổ sung',
    '补素材': 'Bổ sung tư liệu',
    '按建议练': 'Luyện theo gợi ý',
    '去调整课程': 'Đi chỉnh khóa học',
    '补充专项素材': 'Bổ sung tư liệu chuyên đề',
    '去练语序': 'Luyện trật tự từ',
    '看测评报告': 'Xem báo cáo',
    '回课文': 'Về danh sách bài',
    '回课文列表': 'Về danh sách bài',
    '回课文列表': 'Về danh sách bài',
    '回课文': 'Về danh sách bài',
    '回课文': 'Về danh sách bài',
    '回课文': 'Về danh sách bài',
    '返回课文列表': 'Về danh sách bài',
    '返回单元地图': 'Về bản đồ bài',
    '单元地图': 'Bản đồ bài',
    '情景交际': 'Giao tiếp tình huống',
    '提交录音': 'Nộp ghi âm',
    '提交并判定达标': 'Nộp và xét đạt',
    '重新开始': 'Làm lại',
    '让对方再说一遍': 'Cho bạn nói lại',
    '按住说话': 'Giữ để nói',
    '按住录音': 'Giữ để ghi âm',
    '按住跟读': 'Giữ để đọc theo',
    '按住跟读本课生词': 'Giữ để đọc từ mới',
    '按住跟读三句': 'Giữ để đọc ba câu',
    '按住跟读上面的句子': 'Giữ để đọc câu trên',
    '按住复述': 'Giữ để kể lại',
    '重录': 'Ghi lại',
    '循环': 'Lặp',
    '慢速': 'Chậm',
    '播放': 'Phát',
    '检查': 'Kiểm tra',
    '检查语序': 'Kiểm tra trật tự',
    '重排': 'Xếp lại',
    '我已听完，直接解锁': 'Tôi đã nghe xong, mở khóa',
    '回到这条录音': 'Về bản ghi này',
    '开始小测': 'Bắt đầu kiểm tra',
    '查看完整报告': 'Xem báo cáo đầy đủ',
    '打开': 'Mở',
    '继续第 1 课': 'Tiếp bài 1',

    /* 状态 */
    '已完成': 'Đã xong',
    '未练习': 'Chưa luyện',
    '进行中': 'Đang học',
    '待完善': 'Cần bổ sung',
    '已发布': 'Đã phát hành',
    '已下架': 'Đã gỡ',
    '草稿': 'Bản nháp',
    '待批': 'Chờ chấm',
    '已批': 'Đã chấm',
    '完整': 'Đủ',
    '缺解析': 'Thiếu giải thích',
    '待更新': 'Chờ cập nhật',
    '待处理': 'Chờ xử lý',
    '待查看': 'Chờ xem',
    '未读': 'chưa đọc',
    '空': 'Trống',
    '内置示例课': 'Bài mẫu có sẵn',
    '本班课程': 'Bài của lớp',

    /* 首页 */
    '四个板块': 'Bốn khu vực',
    '本课六任务': 'Sáu nhiệm vụ của bài',
    '徽章墙': 'Bộ huy hiệu',
    '最近反馈': 'Phản hồi gần đây',
    '积分': 'Điểm',
    '已完成任务': 'Nhiệm vụ đã xong',
    '今日练习': 'Luyện hôm nay',
    '分钟': 'phút',
    '本周目标': 'Mục tiêu tuần',
    '连续学习 7 天': 'Học 7 ngày liên tục',
    '个板块': 'khu vực',
    '节已完成': 'mục đã xong',
    '枚已获得': 'huy hiệu đã có',
    '条未读': 'chưa đọc',
    '本周薄弱项': 'Điểm yếu tuần này',
    '语音感知': 'Nghe ngữ âm',
    '汉字认读': 'Đọc chữ Hán',
    '词语听辨': 'Nghe từ vựng',
    '句子操练': 'Luyện câu',
    '篇章听读': 'Nghe đoạn văn',
    '个任务': 'nhiệm vụ',
    '个专项': 'chuyên đề',
    '个场景': 'tình huống',
    '份报告': 'báo cáo',
    '语序待补': 'Cần bổ sung trật tự',
    '个待做': 'chưa làm',
    '听辨答对': 'Trả lời đúng',
    '组句拼对': 'Ghép câu đúng',
    '完成录音': 'Hoàn thành ghi âm',
    '一节全部达标': 'Một mục đạt hết',
    '提交交际录音': 'Nộp ghi âm giao tiếp',
    '听音入门': 'Nhập môn nghe',
    '识字能手': 'Giỏi nhận chữ',
    '句式搭手': 'Thạo ghép câu',
    '开口达人': 'Dám mở lời',
    '偏误克星': 'Khắc tinh lỗi',
    '单元通关': 'Hoàn thành bài',

    /* 任务 / 口语形式 */
    '听音辨调': 'Nghe phân biệt thanh điệu',
    '送气对比': 'So sánh âm bật hơi',
    '调形跟读': 'Đọc theo thanh điệu',
    '送气音对比': 'So sánh âm bật hơi',
    '送气音对比听辨': 'Nghe phân biệt âm bật hơi',
    '跟读调形对比': 'So sánh đường nét thanh điệu',
    '翻牌配对': 'Lật thẻ ghép cặp',
    '听音选字': 'Nghe chọn chữ',
    '汉越音提示': 'Gợi ý âm Hán-Việt',
    '词族归类': 'Phân loại nhóm từ',
    '易混词语': 'Từ dễ nhầm',
    '易混词语听辨': 'Nghe phân biệt từ dễ nhầm',
    '语境填空': 'Điền từ theo ngữ cảnh',
    '听句选义': 'Nghe câu chọn nghĩa',
    '词块组句': 'Ghép cụm thành câu',
    '核心句式': 'Mẫu câu chính',
    '整篇听读': 'Nghe cả bài',
    '听力判断': 'Phán đoán nghe hiểu',
    '复述录音': 'Ghi âm kể lại',
    '本课重点提示': 'Trọng tâm bài học',
    '分步练习条': 'Thanh các bước',
    '达标条件': 'Điều kiện đạt',
    '教师批注': 'Nhận xét giáo viên',
    '越南语提示': 'Gợi ý tiếng Việt',
    '本节进度': 'Tiến độ mục này',
    '完成本节练习任务': 'Hoàn thành bài tập mục này',
    '提交至少 1 段录音': 'Nộp ít nhất 1 bản ghi âm',
    '查看教师批注与难点提示': 'Xem nhận xét và gợi ý',
    '重点提示': 'Trọng tâm',
    '标准调形': 'Thanh điệu chuẩn',
    '全文对照已锁定': 'Bản đối chiếu đang khóa',
    '全文文本对照': 'Đối chiếu toàn văn',
    '按提示复述': 'Kể lại theo gợi ý',
    '分句回放': 'Phát lại từng câu',
    '整篇音频': 'Âm thanh cả bài',
    '示范音': 'Âm mẫu',
    '标准音': 'Âm chuẩn',
    '慢速 · 循环': 'Chậm · Lặp',
    '录音仅用于课堂练习': 'Ghi âm chỉ dùng cho luyện tập',
    '录音最长 30 秒': 'Tối đa 30 giây',
    '最长 30 秒 · 可重录': 'Tối đa 30 giây · ghi lại được',
    '建议每句 3—5 秒': 'Mỗi câu 3–5 giây',
    '任务要求': 'Yêu cầu nhiệm vụ',
    '提交后': 'Sau khi nộp',
    '关键词支架': 'Từ khóa gợi ý',
    '人机对话': 'Hội thoại với máy',
    '双人课堂任务': 'Nhiệm vụ cặp đôi',
    '系统角色 · 人机对话': 'Vai hệ thống · hội thoại với máy',
    '轮到你了 —— 按住下面的按钮回答': 'Đến lượt bạn — giữ nút bên dưới để trả lời',
    '你的回合': 'Lượt của bạn',
    '结束后自评': 'Tự đánh giá sau khi xong',
    '选择模式': 'Chọn chế độ',
    '任务库': 'Thư viện nhiệm vụ',
    '六个场景': 'Sáu tình huống',
    '情景交际': 'Giao tiếp tình huống',
    '自我介绍': 'Tự giới thiệu',
    '食堂点餐': 'Gọi món ở căng tin',
    '问路指路': 'Hỏi và chỉ đường',
    '预约老师': 'Đặt lịch gặp giáo viên',
    '就医看病': 'Đi khám bệnh',
    '请假说明': 'Xin nghỉ học',
    '场景': 'Tình huống',

    /* 工坊 / 测评 */
    '五维能力雷达': 'Radar năng lực 5 chiều',
    '错题营': 'Kho câu sai',
    '六类专项训练营': 'Sáu chuyên đề luyện',
    '声调训练营': 'Luyện thanh điệu',
    '送气 / 不送气辨析': 'Phân biệt bật hơi / không bật hơi',
    '平翘舌与前后鼻音': 'Phân biệt âm uốn lưỡi và mũi',
    '汉越音混淆字': 'Chữ dễ lẫn âm Hán-Việt',
    '同音近义词辨析': 'Phân biệt từ đồng âm gần nghĩa',
    '语序专项': 'Chuyên đề trật tự từ',
    '最强项': 'Mạnh nhất',
    '最需补': 'Cần bổ sung',
    '声调': 'Thanh điệu',
    '语音': 'Ngữ âm',
    '词汇': 'Từ vựng',
    '语序': 'Trật tự từ',
    '交际': 'Giao tiếp',
    '综合': 'Tổng hợp',
    '上月': 'Tháng trước',
    '能力变化': 'Thay đổi năng lực',
    '五维能力对比': 'So sánh 5 chiều',
    '综合分进步曲线': 'Đường tiến bộ',
    '本次错题清单': 'Danh sách câu sai',
    '学习建议': 'Gợi ý học tập',
    '阶段测评报告': 'Báo cáo giai đoạn',
    '单元小测 · 第 1 课': 'Kiểm tra bài 1',
    '上次成绩': 'Điểm lần trước',
    '不排名': 'Không xếp hạng',
    '仅自己可见': 'Chỉ mình xem',
    '连续 6 周上升': 'Tăng 6 tuần liền',
    '纵向自我对比，不做班级排名': 'So sánh với chính mình, không xếp hạng',
    '听力客观题': 'Câu nghe hiểu',
    '口语复述': 'Kể lại bằng lời',
    '近 30 天': '30 ngày qua',
    '较上月': 'so với tháng trước',

    /* 教师端 */
    '关键数据': 'Số liệu chính',
    '等你处理': 'Chờ bạn xử lý',
    '常用操作': 'Thao tác thường dùng',
    '待批阅录音': 'Ghi âm chờ chấm',
    '待完善课程': 'Khóa học cần bổ sung',
    '管理班级': 'Lớp quản lý',
    '课程总量': 'Tổng khóa học',
    '班级完成率': 'Tỷ lệ hoàn thành lớp',
    '高频偏误': 'Lỗi thường gặp',
    '本周新增素材': 'Tư liệu mới tuần này',
    '班级完成率趋势': 'Xu hướng hoàn thành lớp',
    '各任务完成率': 'Tỷ lệ theo từng nhiệm vụ',
    '全班高频偏误': 'Lỗi thường gặp của lớp',
    '学生测评报告汇总': 'Tổng hợp báo cáo học viên',
    '录音列表': 'Danh sách ghi âm',
    '全部班级': 'Tất cả lớp',
    '全部课程': 'Tất cả khóa',
    '全部任务': 'Tất cả nhiệm vụ',
    '最近 7 天': '7 ngày qua',
    '学生': 'Học viên',
    '练习板块': 'Phần luyện',
    '录音': 'Ghi âm',
    '提交时间': 'Thời gian nộp',
    '状态': 'Trạng thái',
    '操作': 'Thao tác',
    '批阅': 'Chấm bài',
    '标记偏误类型': 'Đánh dấu loại lỗi',
    '文字评语（学生端即时可见）': 'Nhận xét (học viên thấy ngay)',
    '常用评语模板': 'Mẫu nhận xét',
    '保存评语': 'Lưu nhận xét',
    '下载录音': 'Tải ghi âm',
    '课程名称': 'Tên khóa học',
    '课程简介': 'Giới thiệu khóa học',
    '课程标签': 'Nhãn khóa học',
    '开放班级（可多选）': 'Mở cho lớp (chọn nhiều)',
    '素材上传': 'Tải tư liệu lên',
    '解析进度': 'Tiến độ phân tích',
    '基础信息': 'Thông tin cơ bản',
    '基础信息完整': 'Thông tin đủ',
    '填写基础信息': 'Điền thông tin',
    '上传素材': 'Tải tư liệu',
    '自动解析': 'Tự động phân tích',
    '校对并发布': 'Duyệt và phát hành',
    '提取篇章文本': 'Trích văn bản',
    '提取生字生词': 'Trích từ mới',
    '识别句式': 'Nhận diện mẫu câu',
    '组装六任务框架': 'Ghép khung 6 nhiệm vụ',
    '等待上传': 'Chờ tải lên',
    '解析中': 'Đang phân tích',
    '解析完成': 'Phân tích xong',
    '处理中': 'Đang xử lý',
    '语音重难点': 'Trọng điểm ngữ âm',
    '越南语难点提示': 'Gợi ý khó bằng tiếng Việt',
    '配套示范音频': 'Âm thanh mẫu kèm theo',
    '发布设置': 'Cài đặt phát hành',
    '开放给班级': 'Mở cho lớp',
    '允许学生自由选节': 'Cho học viên tự chọn mục',
    '题目管理': 'Quản lý câu hỏi',
    '新增题目': 'Thêm câu hỏi',
    '六个任务': 'Sáu nhiệm vụ',
    '完成度检查': 'Kiểm tra mức hoàn thành',
    '识别稿': 'Bản nhận dạng',
    '学生端预览': 'Xem như học viên',
    '内容': 'Nội dung',
    '任务': 'Nhiệm vụ',
    '班级学生': 'Học viên lớp',
    '绑定 1 个班级': 'Đã gắn 1 lớp',
    '2 个任务内容为空': '2 nhiệm vụ còn trống',
    '篇章听读缺示范音频': 'Thiếu âm mẫu cho nghe đọc',
    '班级绑定课程': 'Khóa học của lớp',
    '入班方式': 'Cách vào lớp',
    '加入码': 'Mã lớp',
    '我的班级': 'Lớp của tôi',
    '全部素材': 'Tất cả tư liệu',
    '快速上传': 'Tải lên nhanh',
    '存储与配额': 'Dung lượng',
    '识别质量提示': 'Chất lượng nhận dạng',
    '拖拽文件到此处': 'Kéo tệp vào đây',
    '拖拽 PDF / PPT 到这里，或点击选择文件': 'Kéo tệp PDF / PPT vào đây',
    '选择文件': 'Chọn tệp',
    '仅用于课堂练习': 'Chỉ dùng cho luyện tập',
    '导出报表': 'Xuất báo cáo',
    '报表': 'Báo cáo',
    '数据每小时更新一次': 'Dữ liệu cập nhật mỗi giờ',
    '数据概览': 'Tổng quan số liệu',
    '全部任务': 'Tất cả nhiệm vụ',

    /* 登录页 */
    '学生登录': 'Đăng nhập học viên',
    '学生姓名': 'Họ tên học viên',
    '班级号': 'Mã lớp',
    '进入课堂': 'Vào lớp',
    '测试入口 · 免登录体验': 'Lối vào thử · không cần đăng nhập',
    '或': 'hoặc',
    '越南语辅助': 'Trợ giúp tiếng Việt',
    '切换语言': 'Đổi ngôn ngữ',

    /* 整句（正文说明） */
    '今天已练 26 分钟，再练 4 分钟就达成今日目标。': 'Hôm nay đã luyện 26 phút, thêm 4 phút nữa là đạt mục tiêu.',
    '上次练到《画家和他的孙女》的「句子操练」，还差一节就通关。':
      'Lần trước đã học tới「Luyện câu」của bài 1, còn một mục nữa là xong bài.',
    '王雪老师批注了你的「跟读调形」录音': 'Cô Vương Tuyết đã nhận xét bản ghi「Đọc theo thanh điệu」',
    '内侧示例课全部同学可见；本班课程由老师上传素材并发布后出现。每课六个任务，自由选择顺序。':
      'Bài mẫu ai cũng xem được; bài của lớp xuất hiện sau khi giáo viên tải tư liệu và phát hành. Mỗi bài có năm mục, chọn thứ tự tùy ý.',
    '内置示例课全部同学可见；本班课程由老师上传素材并发布后出现。每课六个任务，自由选择顺序。':
      'Bài mẫu ai cũng xem được; bài của lớp xuất hiện sau khi giáo viên tải tư liệu và phát hành. Mỗi bài có năm mục, chọn thứ tự tùy ý.',
    '音频优先、任务自由选择。今天已练 26 分钟，完成 2 个任务，再练 4 分钟就达成今日目标。':
      'Ưu tiên nghe, tự chọn mục. Hôm nay đã luyện 26 phút, xong 2 mục, thêm 4 phút là đạt mục tiêu.',
    '家庭 · 代际 · 叙事　|　六个任务，不设前置门槛，你可以任意选择顺序。':
      'Gia đình · thế hệ · tự sự　|　Năm mục luyện, không khóa mở, bạn chọn thứ tự tùy ý.',
    '五维能力雷达看强弱项；错题自动归营并标注来源课程；六类专项练习按偏误类型逐个清掉。':
      'Radar 5 chiều cho thấy điểm mạnh yếu; câu sai tự động gom lại kèm bài gốc; sáu chuyên đề luyện theo từng loại lỗi.',
    '六个真实场景，只给关键词支架、不给完整句子。人机对话或双人课堂任务，按住录音回答。':
      'Sáu tình huống thật, chỉ gợi ý từ khóa, không cho câu hoàn chỉnh. Hội thoại với máy hoặc nhiệm vụ cặp đôi, giữ nút để trả lời.',
    '单元小测即时出分并逐题解析；阶段报告只做纵向自我对比，不排名、不公开。':
      'Kiểm tra bài chấm ngay và giải thích từng câu; báo cáo giai đoạn chỉ so sánh với chính mình, không xếp hạng.',
    '音频优先、任务自由选择。今天已练 26 分钟，再练 4 分钟就达成今日目标。':
      'Ưu tiên nghe, tự chọn mục. Hôm nay đã luyện 26 phút, thêm 4 phút là đạt mục tiêu.',
    '「妈」的第一声起音偏低，后半段掉下来了……': '「妈」thanh 1 lên hơi thấp, nửa sau bị trượt xuống…',
    '重点在声调稳定与「把」字句的处置语序。越南语常把处所放在动词前，这里需要刻意练习把宾语提前 —— 建议先做语音感知，再做句子操练。':
      'Trọng tâm là thanh điệu ổn định và trật tự câu chữ 把. Tiếng Việt thường đặt nơi chốn trước động từ, cần luyện đưa tân ngữ lên trước — nên học mục Nghe ngữ âm rồi tới Luyện câu.',
    '先听两遍再选择。答错只会给出听觉方向提示，不直接公布答案。':
      'Nghe hai lần rồi chọn. Sai chỉ được gợi ý hướng nghe, không hiện đáp án.',
    '把手掌放在嘴前，能明显感到气流的是送气音 p、t、k。':
      'Đặt tay trước miệng: cảm nhận rõ luồng khí là âm bật hơi p, t, k.',
    '对照标准调形跟读「妈 mā」，注意保持高平，不要往下掉。':
      'Đọc theo thanh điệu chuẩn「妈 mā」, giữ cao và bằng, đừng trượt xuống.',
    '翻开两张牌，配对成功会保留；已配对 <b data-flip-count>0</b> / 6 组。':
      'Lật hai thẻ, ghép đúng sẽ giữ lại; đã ghép <b data-flip-count>0</b> / 6 cặp.',
    '越南语汉越音与汉语读音并不完全对应，需要按汉语拼音重新记。':
      'Âm Hán-Việt không hoàn toàn tương ứng với âm Hán ngữ hiện đại, cần nhớ lại theo pinyin.',
    '注意搭配差别：「年龄 / 年纪」指岁数，「年代」指时期。':
      'Chú ý cách kết hợp: 「年龄 / 年纪」chỉ tuổi, 「年代」chỉ thời kỳ.',
    '依次点击下方词块组成一句话。「把」字句要把宾语放到动词前面。':
      'Lần lượt bấm các cụm bên dưới để thành câu. Câu chữ 把 phải đưa tân ngữ lên trước động từ.',
    '先完整听一遍，再逐句回放听不懂的地方。': 'Nghe trọn một lần, rồi phát lại từng câu chưa hiểu.',
    '根据音频判断对错，三题全对才解锁全文对照。':
      'Phán đoán đúng sai theo âm thanh, đúng cả ba câu mới mở khóa đối chiếu.',
    '完成判断题后解锁 —— 先听再看，避免以读代听。':
      'Mở khóa sau khi làm xong câu phán đoán — nghe trước, xem sau.',
    '用 30 秒复述故事，尽量用上「把」字句。': 'Kể lại câu chuyện trong 30 giây, cố dùng câu chữ 把.',
    '向新同学介绍姓名、国籍、专业与爱好': 'Giới thiệu tên, quốc tịch, chuyên ngành và sở thích với bạn mới',
    '说出菜品、数量，询问价格并付款': 'Nói tên món, số lượng, hỏi giá và thanh toán',
    '问清方向、距离，听懂「往左拐、直走」': 'Hỏi rõ hướng, khoảng cách, hiểu「rẽ trái, đi thẳng」',
    '说明来意、约定时间、确认地点': 'Nói rõ mục đích, hẹn giờ, xác nhận địa điểm',
    '描述症状、时长，听懂医嘱': 'Mô tả triệu chứng, thời gian, hiểu lời dặn của bác sĩ',
    '说明原因、表达歉意、提出补课方案': 'Nêu lý do, xin lỗi, đề xuất học bù',
    '按班级、课程查看各课与任务完成率、全班高频偏误统计与学生测评报告汇总；高频偏误可一键跳转专项素材补充。':
      'Xem tỷ lệ hoàn thành theo lớp, khóa và từng mục; thống kê lỗi thường gặp và tổng hợp báo cáo học viên.',
    '上传课本 PDF 或课件，系统自动解析并组装六任务练习框架，你校对后即可发布给班级。':
      'Tải PDF hoặc slide bài giảng lên, hệ thống tự phân tích và ghép khung 5 mục luyện, bạn duyệt rồi phát hành cho lớp.',
    '统一存储上传的 PDF、课件与音频素材。新建课程时可直接选用，无需重复上传。':
      'Lưu trữ tập trung PDF, slide và âm thanh đã tải lên. Tạo khóa học mới có thể chọn lại, không cần tải lại.',
    '按班级、课程、任务、口语形式与时间范围筛选；播放录音、填写评语、标记偏误类型，评语实时同步给学生。':
      'Lọc theo lớp, khóa, mục, nhiệm vụ giao tiếp và thời gian; nghe lại, viết nhận xét, đánh dấu loại lỗi — nhận xét đồng bộ ngay cho học viên.',

    /* 首页 / 任务页补充 */
    '本周 +215': 'Tuần này +215',
    '3 门课进行中': '3 khóa đang học',
    '仅学生端生效 · 积分与连击不对外展示': 'Chỉ áp dụng cho học viên · điểm và chuỗi ngày không công khai',
    '《画家和他的孙女》· 无先后顺序，任意进入': '《画家和他的孙女》· không theo thứ tự, vào mục nào cũng được',
    '完成 5 次词块组句': 'Hoàn thành 5 lần ghép câu',
    '清零一类高频偏误': 'Xóa hết một loại lỗi thường gặp',
    '一课六任务全部达标': 'Đạt cả sáu nhiệm vụ của một bài',
    '完成第一节语音感知': 'Hoàn thành mục Nghe ngữ âm đầu tiên',
    '汉字配对全部正确': 'Ghép chữ Hán đúng hết',
    '提交一次交际录音': 'Nộp một bản ghi giao tiếp',
    '第一声高平调 · 「把」字句语序': 'Thanh 1 cao - bằng · trật tự câu chữ 把',
    '第 1 课 · 全文示范音频': 'Bài 1 · âm mẫu toàn bài',
    '单音节 · 同音异调组': 'Âm tiết đơn · nhóm đồng âm khác thanh',
    '第一声': 'Thanh 1',
    '第二声': 'Thanh 2',
    '第三声': 'Thanh 3',
    '第四声': 'Thanh 4',
    '不送气': 'Không bật hơi',
    '送气': 'Bật hơi',
    '对立音组 b / p': 'Cặp đối lập b / p',
    '点击标记为已读': 'Bấm để đánh dấu đã đọc',
    '已标记为已读': 'Đã đánh dấu đọc',
    '标准调形 · 第一声（55）': 'Thanh điệu chuẩn · Thanh 1 (55)',
    '高平': 'Cao - bằng',
    '录音保存在本设备': 'Bản ghi lưu trên thiết bị này',
    '2 天前 · 跟读调形': '2 ngày trước · Đọc theo thanh điệu',
    '第 1 课《画家和他的孙女》': 'Bài 1《画家和他的孙女》',
    /* 3.0：六任务与八类口语形式 */
    '本课六任务': 'Sáu nhiệm vụ của bài',
    '六个练习任务': 'Sáu nhiệm vụ luyện tập',
    '六任务': 'Sáu nhiệm vụ',
    '任务': 'Nhiệm vụ',
    '项已完成': 'mục đã xong',
    '已完成任务': 'Nhiệm vụ đã xong',
    '示例课': 'Bài mẫu',
    '教师课程': 'Bài của giáo viên',
    '素材来源': 'Nguồn tư liệu',
    '口语形式': 'Hình thức nói',
    '口语：': 'Nói: ',
    '跟读打分': 'Đọc theo và chấm điểm',
    '影子跟读': 'Đọc bóng (shadowing)',
    '听问即答': 'Nghe hỏi đáp ngay',
    '看图口述': 'Nhìn tranh nói',
    '听后改述': 'Nghe rồi kể lại',
    '角色对话': 'Hội thoại theo vai',
    '信息差任务': 'Nhiệm vụ chênh lệch thông tin',
    '口头接龙': 'Nối chuỗi nói',
    '听词归类': 'Nghe phân loại từ',
    '近义听辨': 'Nghe phân biệt từ gần nghĩa',
    '听句补词': 'Nghe câu điền từ',
    '语序对比': 'So sánh trật tự từ',
    '听音辨形近字': 'Nghe chọn chữ gần hình',
    '整篇听读': 'Nghe cả bài',
    '本课开口安排': 'Lịch nói của bài',
    '第 6 任务': 'Nhiệm vụ 6',
    '情景交际设定': 'Thiết lập giao tiếp',
    'XIN CHÀO · 下午好': 'XIN CHÀO · Chào buổi chiều',
    '昨天': 'Hôm qua'};

  const SKIP = /^(SCRIPT|STYLE|NOSCRIPT|CODE|PRE|TEXTAREA|SVG|PATH|CIRCLE|LINE|POLYGON|TEXT)$/;
  const ATTRS = ['placeholder', 'title', 'aria-label'];

  /* 去掉全部空白后的索引：中文段落常带换行与缩进，用规范化键兜底匹配 */
  const NORM = {};
  Object.keys(DICT).forEach(function (k) {
    NORM[k.replace(/\s+/g, '')] = DICT[k];
  });

  let lang = ZH;

  function get() {
    try {
      const v = window.localStorage.getItem(KEY);
      return v === VI ? VI : ZH;
    } catch (e) { return ZH; }
  }

  function set(v) {
    try { window.localStorage.setItem(KEY, v); } catch (e) { /* ignore */ }
  }

  function translateNode(node, l) {
    if (node.__zhDone) return;
    const raw = node.nodeValue;
    const key = raw.trim();
    if (!key) return;
    if (SKIP.test(node.parentNode && node.parentNode.nodeName)) return;

    let hit = DICT[key];
    if (!hit) hit = NORM[key.replace(/\s+/g, '')];
    if (!hit) return;

    /* 保留原有的首尾空白，避免把排版空格一起换掉 */
    const lead = (raw.match(/^\s*/) || [''])[0];
    const trail = (raw.match(/\s*$/) || [''])[0];
    node.__zhDone = true;
    node.__zh = raw;
    node.__vi = lead + hit + trail;
  }

  function walkText(root, l) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        if (!n.nodeValue || !n.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        if (n.parentNode && n.parentNode.closest &&
            n.parentNode.closest('[data-no-i18n]')) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    let n;
    while ((n = walker.nextNode())) {
      if (!n.__zhDone) translateNode(n, l);
      if (n.__zhDone) n.nodeValue = l === VI ? n.__vi : n.__zh;
    }
  }

  function walkAttrs(root, l) {
    const els = root.querySelectorAll('input, textarea, [title], [aria-label]');
    Array.prototype.forEach.call(els, function (el) {
      ATTRS.forEach(function (attr) {
        const val = el.getAttribute(attr);
        if (!val) return;
        const key = val.trim();
        if (!DICT[key]) return;
        const store = 'zh_' + attr.replace('-', '_');
        if (!el.dataset[store]) el.dataset[store] = val;
        el.setAttribute(attr, l === VI ? DICT[key] : el.dataset[store]);
      });
    });
  }

  function apply(l) {
    lang = l === VI ? VI : ZH;
    document.documentElement.setAttribute('lang', lang === VI ? 'vi' : 'zh-CN');
    document.body.classList.toggle('lang-vi', lang === VI);
    walkText(document.body, lang);
    walkAttrs(document.body, lang);
    set(lang);
    document.querySelectorAll('[data-lang-label]').forEach(function (el) {
      el.textContent = lang === VI ? 'VI' : '中';
    });
    document.querySelectorAll('[data-lang-toggle]').forEach(function (btn) {
      const zh = btn.querySelector('[data-lang-zh]');
      const vi = btn.querySelector('[data-lang-vi]');
      if (zh) zh.classList.toggle('is-on', lang === ZH);
      if (vi) vi.classList.toggle('is-on', lang === VI);
    });
    document.dispatchEvent(new CustomEvent('lang:change', { detail: { lang: lang } }));
  }

  function toggle() {
    apply(lang === VI ? ZH : VI);
  }

  function init() {
    /* 支持 ?lang=vi 直接以越南语打开（便于分享 / 自测） */
    const q = (location.search || '').match(/[?&]lang=(vi|zh)/i);
    apply(q ? q[1].toLowerCase() : get());

    document.addEventListener('click', function (e) {
      if (e.target.closest('[data-lang-toggle]')) {
        e.preventDefault();
        toggle();
      }
    });

    /* 动态渲染出来的内容（列表、对话等）在越南语模式下补翻译 */
    if ('MutationObserver' in window) {
      let queued = false;
      const mo = new MutationObserver(function (records) {
        if (lang !== VI || queued) return;
        queued = true;
        requestAnimationFrame(function () {
          queued = false;
          records.forEach(function (r) {
            Array.prototype.forEach.call(r.addedNodes, function (n) {
              if (n.nodeType === 1) {
                walkText(n, lang);
                walkAttrs(n, lang);
              } else if (n.nodeType === 3 && n.nodeValue && n.nodeValue.trim()) {
                translateNode(n, lang);
                if (n.__zhDone) n.nodeValue = n.__vi;
              }
            });
          });
        });
      });
      mo.observe(document.body, { childList: true, subtree: true });
    }
  }

  return {
    DICT: DICT,
    get: get,
    init: init,
    apply: apply,
    toggle: toggle,
    t: function (zh) { return lang === VI && DICT[zh] ? DICT[zh] : zh; },
    current: function () { return lang; }
  };
})();

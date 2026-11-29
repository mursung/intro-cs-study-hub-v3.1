成员5：章节与一个章节知识点页面初版
这是增量交付包，未读取私有仓库源码，尚未按当前main联调。不要覆盖仓库app.py、requirements.txt或数据库。
包含：learning模块、13章节目录、第一章7个知识点、编号清单与接口提案。
接入：复制learning目录到仓库根目录，在现有app创建后加入：
from learning import learning
app.register_blueprint(learning)
如果已有/chapters或/slides占位路由，请由集成负责人替换对应占位；不要保留重复路由。
独立试运行：使用项目已有虚拟环境，python run_member5.py，再打开http://127.0.0.1:5000/chapters。
课件：本包不重复打包PDF。将已获授权的13个PDF按content.json中的原文件名放入learning/slides/。未放入时PDF入口会返回404，目录和知识点不受影响。不要上传个人电脑绝对路径。
本模块不含刷题实现；练习链接待成员2、3确认。
提交前按团队约定继承公共模板并核对现有路由。文件源码中使用Flask自动转义显示JSON文字。
验证状态：Python语法与JSON编号结构已检查；未完成当前仓库集成、浏览器视觉验收。

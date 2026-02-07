*** Settings ***
Library     ./keywords/wechat_greeting_keywords.py
Resource    ./resources/config.robot

*** Variables ***
${EXECUTION_MODE}    ${EMPTY}
${FILTER_LEVEL}      ${EMPTY}
${MSG_TEMPLATE}      ${EMPTY}
${TARGET_CONTACTS}    ${EMPTY}
${CURRENT_OWNER_ID}    ${EMPTY}    # 当前微信号ID，用于数据隔离

*** Tasks ***
微信问候语
    [Documentation]    根据执行模式执行不同流程
    ...    执行模式: 纯发问候语 / 纯梳理微信好友 / 先梳理微信好友再发问候语 / 执行评分任务 / 执行批量指令 / 执行上次未完成的任务 / 确定执行上次未完成的任务

    # 清除所有截图文件（任务开始前清理）
    清除所有截图

    # 设置 API 基础 URL
    IF    '${API_BASE_URL}' != ''
        设置 API 基础 URL    ${API_BASE_URL}
    END

    # ========== 参数校验 ==========
    # 1. EXECUTION_MODE 是必填参数
    IF    '${EXECUTION_MODE}' == '${EMPTY}'
        Fail    EXECUTION_MODE 参数不能为空，请传入执行模式
    END

    # 2. 当 EXECUTION_MODE 是 '纯发问候语' 时的校验
    IF    '${EXECUTION_MODE}' == '纯发问候语'
        # FILTER_LEVEL 必填且只能是 '所有' 或 '1'/'2'/'3'/'4'/'5'
        IF    '${FILTER_LEVEL}' == '${EMPTY}'
            Fail    FILTER_LEVEL 参数不能为空，请传入过滤级别（所有/1/2/3/4/5）
        END
        IF    '${FILTER_LEVEL}' not in ['所有', '1', '2', '3', '4', '5']
            Fail    FILTER_LEVEL 参数值无效，只能是：所有、1、2、3、4、5
        END
        # MSG_TEMPLATE 必填
        IF    '${MSG_TEMPLATE}' == '${EMPTY}'
            Fail    MSG_TEMPLATE 参数不能为空，请传入问候语模板
        END
    END

    # 3. 当 EXECUTION_MODE 是 '执行评分任务' 或 '执行批量指令' 时的校验
    IF    '${EXECUTION_MODE}' in ['执行评分任务', '执行批量指令']
        IF    not $TARGET_CONTACTS
            Fail    TARGET_CONTACTS 参数不能为空，请传入目标联系人数据
        END
    END
    # ========== 参数校验结束 ==========

    # ========== 根据执行模式执行不同流程 ==========
    IF    '${EXECUTION_MODE}' == '纯发问候语'
        # 根据过滤级别执行不同流程
        IF    '${FILTER_LEVEL}' == '所有'
            # 所有联系人流程
            Log To Console    📋 开始执行：所有联系人流程

            # 激活微信窗口（所有分支都需要）
            ${window_active}=    查找微信窗口
            IF    not ${window_active}
                Fail    微信窗口未找到，请确认微信已启动
            END

            # 识别当前微信号
            ${current_account}=    识别当前微信号
            IF    ${current_account}
                ${CURRENT_OWNER_ID}=    Set Variable    ${current_account}[wxid]
                Log To Console    当前微信号信息: 备注名=${current_account}[remark_name], 微信ID=${current_account}[wxid], 地区=${current_account}[area]
                Log To Console    ✓ 已设置当前微信号ID: ${CURRENT_OWNER_ID}
            ELSE
                Fail    未能识别当前微信号信息，无法继续执行。请确保微信已登录并可见。
            END

            # 打开通讯录（所有分支都需要）
            ${contacts_opened}=    打开通讯录
            IF    not ${contacts_opened}
                Fail    通讯录打开失败，请检查图标配置
            END

            # 检查并打开联系人列表
            ${contacts_list_result}=    检查并打开联系人列表
            IF    ${contacts_list_result} is None
                Fail    联系人列表检查/打开失败，请检查图片配置
            END

            # 点击第一个联系人
            ${click_result}=    点击第一个联系人    ${contacts_list_result}
            IF    not ${click_result}
                Fail    点击第一个联系人失败
            END

            # 遍历联系人列表并提取所有联系人信息
            ${result}=    遍历联系人列表并提取信息

            # 调用好友名字拆分，批量处理所有联系人的名字（会添加 cleaned_name 字段）
            ${result_with_cleaned_name}=    好友名字拆分    ${result}    add_cleaned_field=True

            # 为每个联系人添加 msg 字段（使用清理后的名字拼接 MSG_TEMPLATE，自动添加逗号）
            ${result_with_msg}=    Evaluate    [dict(item, msg=(item.get('cleaned_name', item.get('remark_name', '')) + '，' + '${MSG_TEMPLATE}')) if isinstance(item, dict) else item for item in ($result_with_cleaned_name if isinstance($result_with_cleaned_name, list) else [])]    json

            # 初始化后端任务表
            初始化后端任务表    ${result_with_msg}    account_id=${CURRENT_OWNER_ID}

            # 初始化成功计数器
            ${success_count}=    Set Variable    0

            # 遍历好友列表，搜索并确定每个联系人
            FOR    ${friend}    IN    @{result_with_msg}
                ${remark_name}=    Set Variable    ${friend}[remark_name]
                ${wxid}=    Set Variable    ${friend}[wxid]
                ${msg}=    Set Variable    ${friend.get('msg', '')}
                Log To Console    🔍 正在搜索联系人: ${remark_name} (微信ID: ${wxid})
                ${search_success}=    搜索联系人并确定    ${wxid}    ${remark_name}
                IF    ${search_success}
                    Log To Console    ✓ 成功搜索并进入聊天窗口: ${remark_name}
                    # 发送消息
                    IF    '${msg}' != '${EMPTY}'
                        ${send_success}=    发送消息    ${msg}
                        IF    ${send_success}
                            Log To Console    ✓ 成功发送消息给: ${remark_name} (消息: ${msg})
                            ${success_count}=    Evaluate    ${success_count} + 1
                            # 更新任务进度到后端
                            更新任务进度到后端    ${wxid}    status=completed    account_id=${CURRENT_OWNER_ID}
                        ELSE
                            Log To Console    ✗ 发送消息失败: ${remark_name}
                        END
                    ELSE
                        Log To Console    ⚠️ 消息内容为空，跳过发送: ${remark_name}
                    END
                ELSE
                    Log To Console    ✗ 搜索失败: ${remark_name}
                END
            END

            # 返回结构化字典
            ${res}=    Create Dictionary
            ...    owner_id=${CURRENT_OWNER_ID}
            ...    status=success
            ...    message=问候语发送任务完成
            ...    total_sent=${success_count}
            Log    Return: ${res}

            # 缩小微信窗口
            缩小应用窗口
            
        ELSE IF    '${FILTER_LEVEL}' in ['1', '2', '3', '4', '5']
            
            # 激活微信窗口（所有分支都需要）
            ${window_active}=    查找微信窗口
            IF    not ${window_active}
                Fail    微信窗口未找到，请确认微信已启动
            END

            # 识别当前微信号
            ${current_account}=    识别当前微信号
            IF    ${current_account}
                ${CURRENT_OWNER_ID}=    Set Variable    ${current_account}[wxid]
                Log To Console    当前微信号信息: 备注名=${current_account}[remark_name], 微信ID=${current_account}[wxid], 地区=${current_account}[area]
                Log To Console    ✓ 已设置当前微信号ID: ${CURRENT_OWNER_ID}
            ELSE
                Fail    未能识别当前微信号信息，无法继续执行。请确保微信已登录并可见。
            END

            # 打开通讯录（所有分支都需要）
            ${contacts_opened}=    打开通讯录
            IF    not ${contacts_opened}
                Fail    通讯录打开失败，请检查图标配置
            END

            # 1. 调用接口获取数据
            ${resp}=    从后端获取活人分数数据    ${FILTER_LEVEL}    account_id=${CURRENT_OWNER_ID}
            
            # 2. 检查返回状态
            ${status}=    Set Variable    ${resp.get("status", "error")}
            
            IF    '${status}' == 'error'
                ${error_type}=    Set Variable    ${resp.get("error_type", "")}
                
                IF    '${error_type}' == 'TABLE_NOT_FOUND'
                    Fail    检测到数据库表未初始化，请尝试重启服务端程序，系统将自动创建表。
                ELSE IF    '${error_type}' == 'NO_DATA_AT_ALL'
                    Fail    暂未发现有效数据。请先执行[纯梳理好友]功能进行初始化扫描。
                ELSE IF    '${error_type}' == 'FILTER_NO_MATCH'
                    Fail    目前没有评分系数为 ${FILTER_LEVEL} 的好友。请先执行[纯梳理好友]以更新数据评分。
                ELSE
                    ${error_msg}=    Set Variable    ${resp.get("detail", "未知系统错误")}
                    Fail    获取数据失败: ${error_msg}
                END
            END
            
            # 3. 只有成功后才会获取数据并继续执行
            ${result}=    Set Variable    ${resp.get("data", [])}
            ${count}=     Set Variable    ${resp.get("total", 0)}
            Log To Console    成功获取分数为 ${FILTER_LEVEL} 的好友，共 ${count} 条
            
            # 调用好友名字拆分，批量处理所有联系人的名字（会添加 cleaned_name 字段）
            ${result_with_cleaned_name}=    好友名字拆分    ${result}    add_cleaned_field=True
            
            # 为每个联系人添加 msg 字段（使用清理后的名字拼接 MSG_TEMPLATE，自动添加逗号）
            ${result_with_msg}=    Evaluate    [dict(item, msg=(item.get('cleaned_name', item.get('remark_name', '')) + '，' + '${MSG_TEMPLATE}')) if isinstance(item, dict) else item for item in ($result_with_cleaned_name if isinstance($result_with_cleaned_name, list) else [])]    json
            
            # 初始化后端任务表
            初始化后端任务表    ${result_with_msg}    account_id=${CURRENT_OWNER_ID}
            
            # 初始化成功计数器
            ${success_count}=    Set Variable    0
            
            # 遍历好友列表，搜索并确定每个联系人，然后发送消息
            FOR    ${friend}    IN    @{result_with_msg}
                ${remark_name}=    Set Variable    ${friend}[remark_name]
                ${wxid}=    Set Variable    ${friend}[wxid]
                ${msg}=    Set Variable    ${friend.get('msg', '')}
                Log To Console    🔍 正在搜索联系人: ${remark_name} (微信ID: ${wxid})
                ${search_success}=    搜索联系人并确定    ${wxid}    ${remark_name}
                IF    ${search_success}
                    Log To Console    ✓ 成功搜索并进入聊天窗口: ${remark_name}
                    # 发送消息
                    IF    '${msg}' != '${EMPTY}'
                        ${send_success}=    发送消息    ${msg}
                        IF    ${send_success}
                            Log To Console    ✓ 成功发送消息给: ${remark_name} (消息: ${msg})
                            ${success_count}=    Evaluate    ${success_count} + 1
                            # 更新任务进度到后端
                            更新任务进度到后端    ${wxid}    status=completed    account_id=${CURRENT_OWNER_ID}
                        ELSE
                            Log To Console    ✗ 发送消息失败: ${remark_name}
                        END
                    ELSE
                        Log To Console    ⚠️ 消息内容为空，跳过发送: ${remark_name}
                    END
                ELSE
                    Log To Console    ✗ 搜索失败: ${remark_name}
                END
            END

            # 返回结构化字典
            ${res}=    Create Dictionary
            ...    owner_id=${CURRENT_OWNER_ID}
            ...    status=success
            ...    message=问候语发送任务完成
            ...    total_sent=${success_count}
            Log    Return: ${res}

            # 缩小微信窗口
            缩小应用窗口
            
        END
        
    ELSE IF    '${EXECUTION_MODE}' == '纯梳理微信好友'
        # 执行梳理微信好友流程
        Log To Console    📋 开始执行：纯梳理微信好友

        # 激活微信窗口（所有分支都需要）
        ${window_active}=    查找微信窗口
        IF    not ${window_active}
            Fail    微信窗口未找到，请确认微信已启动
        END

        # 识别当前微信号
        ${current_account}=    识别当前微信号
        IF    ${current_account}
            ${CURRENT_OWNER_ID}=    Set Variable    ${current_account}[wxid]
            Log To Console    当前微信号信息: 备注名=${current_account}[remark_name], 微信ID=${current_account}[wxid], 地区=${current_account}[area]
            Log To Console    ✓ 已设置当前微信号ID: ${CURRENT_OWNER_ID}
        ELSE
            Fail    未能识别当前微信号信息，无法继续执行。请确保微信已登录并可见。
        END

        # 打开通讯录（所有分支都需要）
        ${contacts_opened}=    打开通讯录
        IF    not ${contacts_opened}
            Fail    通讯录打开失败，请检查图标配置
        END

        # 检查并打开联系人列表
        ${contacts_list_result}=    检查并打开联系人列表
        IF    ${contacts_list_result} is None
            Fail    联系人列表检查/打开失败，请检查图片配置
        END

        # 点击第一个联系人
        ${click_result}=    点击第一个联系人    ${contacts_list_result}
        IF    not ${click_result}
            Fail    点击第一个联系人失败
        END

        # 遍历联系人列表并提取所有联系人信息
        ${result}=    遍历联系人列表并提取信息

        # 显示提取结果
        FOR    ${friend}    IN    @{result}
            Log To Console    联系人: ${friend}
        END

        ${count}=    Get Length    ${result}
        Log To Console    ✅ 共提取到 ${count} 个联系人信息


        # 发送当前提取的活人名单到后端进行同步（全量同步模式）
        ${sync_result}=    发送联系人数据到后端    ${result}    is_full_sync=True    account_id=${CURRENT_OWNER_ID}
        
        # 从后端获取最新的全量分数映射表
        ${scores_dict}=    从后端获取联系人分数映射    account_id=${CURRENT_OWNER_ID}
        
        # 合并分数
        ${active_contacts_with_scores}=    合并活人数据与后端分数    ${result}    ${scores_dict}
        
        IF    ${active_contacts_with_scores} is not None
            # 调用好友名字拆分，为每个联系人添加 cleaned_name 字段
            ${active_contacts_with_cleaned_name}=    好友名字拆分    ${active_contacts_with_scores}    add_cleaned_field=True
            
            ${db_count}=    Get Length    ${active_contacts_with_cleaned_name}
            Log To Console    ✅ 成功同步并匹配分数，共 ${db_count} 条活人数据
            ${res}=    Create Dictionary
            ...    type=pure_scan
            ...    owner_id=${CURRENT_OWNER_ID}
            ...    count=${db_count}
            ...    data=${active_contacts_with_cleaned_name}
            Log    Return: ${res}
        ELSE
            Log To Console    ⚠️ 合并分数失败
        
        END
        
        # 缩小微信窗口
        缩小应用窗口
        
    ELSE IF    '${EXECUTION_MODE}' == '先梳理微信好友再发问候语'
        # 激活微信窗口（所有分支都需要）
        ${window_active}=    查找微信窗口
        IF    not ${window_active}
            Fail    微信窗口未找到，请确认微信已启动
        END

        # 识别当前微信号
        ${current_account}=    识别当前微信号
        IF    ${current_account}
            ${CURRENT_OWNER_ID}=    Set Variable    ${current_account}[wxid]
            Log To Console    当前微信号信息: 备注名=${current_account}[remark_name], 微信ID=${current_account}[wxid], 地区=${current_account}[area]
            Log To Console    ✓ 已设置当前微信号ID: ${CURRENT_OWNER_ID}
        ELSE
            Fail    未能识别当前微信号信息，无法继续执行。请确保微信已登录并可见。
        END

        # 打开通讯录（所有分支都需要）
        ${contacts_opened}=    打开通讯录
        IF    not ${contacts_opened}
            Fail    通讯录打开失败，请检查图标配置
        END

        # 检查并打开联系人列表
        ${contacts_list_result}=    检查并打开联系人列表
        IF    ${contacts_list_result} is None
            Fail    联系人列表检查/打开失败，请检查图片配置
        END

        # 点击第一个联系人
        ${click_result}=    点击第一个联系人    ${contacts_list_result}
        IF    not ${click_result}
            Fail    点击第一个联系人失败
        END

        # 遍历联系人列表并提取所有联系人信息
        ${result}=    遍历联系人列表并提取信息

        # 显示提取结果
        FOR    ${friend}    IN    @{result}
            Log To Console    联系人: ${friend}
        END

        ${count}=    Get Length    ${result}
        Log To Console    ✅ 共提取到 ${count} 个联系人信息


        # 发送当前提取的活人名单到后端进行同步（全量同步模式）
        ${sync_result}=    发送联系人数据到后端    ${result}    is_full_sync=True    account_id=${CURRENT_OWNER_ID}
        
        # 从后端获取最新的全量分数映射表
        ${scores_dict}=    从后端获取联系人分数映射    account_id=${CURRENT_OWNER_ID}
        
        # 合并分数
        ${active_contacts_with_scores}=    合并活人数据与后端分数    ${result}    ${scores_dict}
        
        IF    ${active_contacts_with_scores} is not None
            # 调用好友名字拆分，为每个联系人添加 cleaned_name 字段
            ${active_contacts_with_cleaned_name}=    好友名字拆分    ${active_contacts_with_scores}    add_cleaned_field=True
            
            ${db_count}=    Get Length    ${active_contacts_with_cleaned_name}
            Log To Console    ✅ 成功同步并匹配分数，共 ${db_count} 条活人数据
            ${res}=    Create Dictionary
            ...    type=scan_and_greet
            ...    owner_id=${CURRENT_OWNER_ID}
            ...    count=${db_count}
            ...    data=${active_contacts_with_cleaned_name}
            Log    Return: ${res}
        ELSE
            Log To Console    ⚠️ 合并分数失败
        END
        
        # 缩小微信窗口
        缩小应用窗口
        
    ELSE IF    '${EXECUTION_MODE}' == '执行评分任务'
        # 执行评分任务流程
        Log To Console    📋 开始执行：执行评分任务
        
        # 解析 TARGET_CONTACTS（JSON 字符串格式）
        # 格式示例: {"account_id": "wxid_xxxx123", "contacts_info": [{"remark_name": "爱吃玉米u", "wxid": "D0071015", "score": 1}, {"remark_name": "A鞋", "wxid": "ac889670", "score": 4}]}
        Log To Console    📝 接收到的评分数据: ${TARGET_CONTACTS}
        
        # 解析 JSON 字符串
        ${parsed_data}=    Evaluate    json.loads($TARGET_CONTACTS) if isinstance($TARGET_CONTACTS, str) else $TARGET_CONTACTS    json
        
        # 提取 account_id 和 contacts_info
        ${account_id}=    Set Variable    ${parsed_data.get('account_id', '')}
        ${parsed_contacts}=    Set Variable    ${parsed_data.get('contacts_info', [])}
        
        # 如果提供了 account_id，使用它作为 CURRENT_OWNER_ID
        IF    '${account_id}' != ''
            ${CURRENT_OWNER_ID}=    Set Variable    ${account_id}
            Log To Console    ✓ 使用传入的 account_id: ${CURRENT_OWNER_ID}
        END
        
        # 调用后端接口更新联系人评分（is_full_sync=False）
        ${sync_result}=    发送联系人数据到后端    ${parsed_contacts}    is_full_sync=False    account_id=${CURRENT_OWNER_ID}
        
        IF    ${sync_result} is not None
            ${res}=    Create Dictionary
            ...    owner_id=${CURRENT_OWNER_ID}
            ...    status=success
            ...    message=评分更新完成
            Log    Return: ${res}
        ELSE
            Fail    评分任务执行失败，请检查后端服务
        END
        
    ELSE IF    '${EXECUTION_MODE}' == '执行批量指令'
        # 执行批量指令流程
        Log To Console    📋 开始执行：执行批量指令
        
        # 1. 安全解析 JSON (使用 $ 符号避免引号转义问题)
        # 格式示例: {"account_id": "wxid_xxxx123", "contacts_info": [{"wxid": "D0071015", "remark_name": "爱吃玉米u", "score": 1, "action": "send", "msg": "你好"}, {"wxid": "ac889670", "remark_name": "A鞋", "score": 4, "action": "delete"}]}
        ${parsed_data}=    Evaluate    json.loads($TARGET_CONTACTS) if isinstance($TARGET_CONTACTS, str) else $TARGET_CONTACTS    json
        
        # 提取 account_id 和 contacts_info
        ${account_id}=    Set Variable    ${parsed_data.get('account_id', '')}
        ${parsed_instructions}=    Set Variable    ${parsed_data.get('contacts_info', [])}
        
        # 如果提供了 account_id，使用它作为 CURRENT_OWNER_ID
        IF    '${account_id}' != ''
            ${CURRENT_OWNER_ID}=    Set Variable    ${account_id}
            Log To Console    ✓ 使用传入的 account_id: ${CURRENT_OWNER_ID}
        END
        
        # 2. 一次性批量更新所有评分（在动作执行前完成，确保后端状态安全）
        Log To Console    📊 批量更新评分，共 ${parsed_instructions.__len__()} 条
        发送联系人数据到后端    ${parsed_instructions}    is_full_sync=False    account_id=${CURRENT_OWNER_ID}
        
        # 初始化后端任务表
        初始化后端任务表    ${parsed_instructions}    account_id=${CURRENT_OWNER_ID}
        
        # 3. 激活微信窗口
        ${window_active}=    查找微信窗口
        IF    not ${window_active}
            Fail    微信窗口未找到，请确认微信已启动
        END

        # 4. 识别当前微信号
        ${current_account}=    识别当前微信号
        IF    ${current_account}
            ${current_wxid}=    Set Variable    ${current_account}[wxid]
            Log To Console    当前微信号信息: 备注名=${current_account}[remark_name], 微信ID=${current_account}[wxid], 地区=${current_account}[area]
            Log To Console    ✓ 当前微信号ID: ${current_wxid}
        ELSE
            Fail    未能识别当前微信号信息，无法继续执行。请确保微信已登录并可见。
        END

        # 5. 对比当前微信号和传入的 account_id
        IF    '${account_id}' != ''
            IF    '${current_wxid}' != '${account_id}'
                Fail    当前登录的微信号(${current_wxid})与传入的account_id(${account_id})不一致，请登录弹窗前的微信
            ELSE
                Log To Console    ✓ 微信号验证通过: ${current_wxid}
            END
        END

        # 6. 打开通讯录
        ${contacts_opened}=    打开通讯录
        IF    not ${contacts_opened}
            Fail    通讯录打开失败，请检查图标配置
        END
        
        # 7. 遍历执行具体动作（只负责微信端操作）
        FOR    ${item}    IN    @{parsed_instructions}
            ${remark_name}=    Set Variable    ${item.get('remark_name', '')}
            ${wxid}=    Set Variable    ${item['wxid']}
            ${action}=    Set Variable    ${item.get('action', 'none')}
            
            Log To Console    正在处理: ${wxid} | 动作: ${action}
            
            # --- 动作执行分支 ---
            IF    '${action}' == 'delete'
                Log To Console    🚨 执行删除操作: ${remark_name} (微信ID: ${wxid})
                
                # 步骤1: 搜索联系人并确定（进入聊天窗口）
                Log To Console    🔍 步骤1: 搜索联系人并确定...
                ${search_success}=    搜索联系人并确定    ${wxid}    ${remark_name}
                IF    not ${search_success}
                    Log To Console    ✗ 搜索联系人失败: ${wxid}
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=搜索联系人失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤1完成: 成功进入聊天窗口
                
                # 步骤2: 点击右上角更多选项
                Log To Console    🔍 步骤2: 点击右上角更多选项...
                ${more_options_res}=    点击右上角更多选项
                ${more_options_success}=    Set Variable    ${more_options_res}[success]
                IF    not ${more_options_success}
                    Log To Console    ✗ 点击右上角更多选项失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击右上角更多选项失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤2完成: 成功点击右上角更多选项
                
                # 步骤3: 点击用户头像
                Log To Console    🔍 步骤3: 点击用户头像...
                ${avatar_res}=    点击用户头像    remark_name=${remark_name}
                ${avatar_success}=    Set Variable    ${avatar_res}[success]
                ${avatar_position}=    Set Variable    ${avatar_res}[click_position]
                IF    not ${avatar_success}
                    Log To Console    ✗ 点击用户头像失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击用户头像失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤3完成: 成功点击用户头像
                
                # 步骤4: 核对好友信息
                Log To Console    🔍 步骤4: 核对好友信息...
                ${verify_res}=    核对好友信息    expected_remark=${remark_name}    expected_wxid=${wxid}    avatar_position=${avatar_position}
                ${verify_success}=    Set Variable    ${verify_res}[success]
                IF    not ${verify_success}
                    Log To Console    ✗ 好友信息核对失败: ${verify_res}[message]
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=好友信息核对失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤4完成: 好友信息核对成功
                
                # 步骤5: 点击用户信息弹窗更多选项
                Log To Console    🔍 步骤5: 点击用户信息弹窗更多选项...
                ${user_more_res}=    点击用户信息弹窗更多选项    avatar_position=${avatar_position}    verify_result=${verify_res}
                ${user_more_success}=    Set Variable    ${user_more_res}[success]
                ${user_more_position}=    Set Variable    ${user_more_res}[click_position]
                IF    not ${user_more_success}
                    Log To Console    ✗ 点击用户信息弹窗更多选项失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击用户信息弹窗更多选项失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤5完成: 成功点击用户信息弹窗更多选项
                
                # 步骤6: 点击删除联系人按钮
                Log To Console    🔍 步骤6: 点击删除联系人按钮...
                ${delete_btn_res}=    点击删除联系人按钮    more_options_position=${user_more_position}
                ${delete_btn_success}=    Set Variable    ${delete_btn_res}[success]
                IF    not ${delete_btn_success}
                    Log To Console    ✗ 点击删除联系人按钮失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击删除联系人按钮失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤6完成: 成功点击删除联系人按钮
                
                # 步骤7: 点击确认删除按钮
                Log To Console    🔍 步骤7: 点击确认删除按钮...
                ${confirm_res}=    点击确认删除按钮    more_options_position=${user_more_position}
                ${confirm_success}=    Set Variable    ${confirm_res}[success]
                IF    not ${confirm_success}
                    Log To Console    ✗ 点击确认删除按钮失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击确认删除按钮失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤7完成: 成功点击确认删除按钮
                
                # 删除成功，同步到后端为离线
                Log To Console    ✅ 删除操作完成，同步状态到后端...
                ${sync_data}=    Evaluate    [{"wxid": "${wxid}", "is_active": 0}]    json
                发送联系人数据到后端    ${sync_data}    is_full_sync=False    account_id=${CURRENT_OWNER_ID}
                
                # 更新任务进度到后端
                更新任务进度到后端    ${wxid}    status=completed    account_id=${CURRENT_OWNER_ID}
                
                Log To Console    ✅ 删除成功: ${remark_name} (${wxid})
                ${res}=    Create Dictionary
                ...    owner_id=${CURRENT_OWNER_ID}
                ...    status=success
                ...    message=删除成功: ${wxid}
                Log    Return: ${res}
                CONTINUE    # 删除后不执行后续发信
            ELSE IF    '${action}' == 'send'
                # 优先使用个人 msg，没有则看全局 MSG_TEMPLATE
                ${final_msg}=    Evaluate    $item.get('msg') if $item.get('msg') else '${MSG_TEMPLATE}'    json
                Log To Console    🔍 正在搜索联系人: ${remark_name} (微信ID: ${wxid})
                ${search_success}=    搜索联系人并确定    ${wxid}    ${remark_name}
                IF    ${search_success}
                    Log To Console    ✓ 成功搜索并进入聊天窗口: ${remark_name}
                    # 发送消息
                    IF    '${final_msg}' != '${EMPTY}'
                        ${send_success}=    发送消息    ${final_msg}
                        IF    ${send_success}
                            Log To Console    ✓ 成功发送消息给: ${remark_name}
                            # 更新任务进度到后端
                            更新任务进度到后端    ${wxid}    status=completed    account_id=${CURRENT_OWNER_ID}
                        ELSE
                            Log To Console    ✗ 发送消息失败: ${remark_name}
                            更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                        END
                    ELSE
                        Log To Console    ⚠️ 消息内容为空，跳过发送: ${remark_name}
                        更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    END
                ELSE
                    Log To Console    ✗ 搜索失败: ${remark_name}
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                END
            END
        END
        
        Log To Console    ✅ 批量指令执行完成
        ${res}=    Create Dictionary
        ...    owner_id=${CURRENT_OWNER_ID}
        ...    status=success
        ...    message=批量指令执行完成
        Log    Return: ${res}

        # 缩小微信窗口
        缩小应用窗口
        
    ELSE IF    '${EXECUTION_MODE}' == '执行上次未完成的任务'
        # ========== 执行上次未完成的任务 ==========
        # 只获取待完成任务列表，不执行
        
        Log To Console    📋 开始执行：执行上次未完成的任务
        
        # 激活微信窗口（所有分支都需要）
        ${window_active}=    查找微信窗口
        IF    not ${window_active}
            Fail    微信窗口未找到，请确认微信已启动
        END

        # 识别当前微信号（必须）
        ${current_account}=    识别当前微信号
        IF    ${current_account}
            ${CURRENT_OWNER_ID}=    Set Variable    ${current_account}[wxid]
            Log To Console    当前微信号信息: 备注名=${current_account}[remark_name], 微信ID=${current_account}[wxid], 地区=${current_account}[area]
            Log To Console    ✓ 已设置当前微信号ID: ${CURRENT_OWNER_ID}
        ELSE
            Fail    未能识别当前微信号信息，无法继续执行。请确保微信已登录并可见。
        END

        
        # 从后端获取待完成任务列表（status='pending'）
        ${pending_list}=    从后端获取待完成任务列表    account_id=${CURRENT_OWNER_ID}
        
        IF    ${pending_list} is None or ${pending_list.__len__()} == 0
            Log To Console    ⚠️ 没有待完成的任务
            ${empty_list}=    Create List
            ${res}=    Create Dictionary
            ...    type=resume_task
            ...    owner_id=${CURRENT_OWNER_ID}
            ...    status=success
            ...    message=没有待完成的任务
            ...    total_pending=0
            ...    data=${empty_list}
            Log    Return: ${res}
        ELSE
            Log To Console    📊 获取到 ${pending_list.__len__()} 个待完成任务
            ${res}=    Create Dictionary
            ...    type=resume_task
            ...    owner_id=${CURRENT_OWNER_ID}
            ...    status=success
            ...    message=获取待完成任务列表成功
            ...    total_pending=${pending_list.__len__()}
            ...    data=${pending_list}
            Log    Return: ${res}
        END
        
        # 缩小微信窗口
        缩小应用窗口
        
    ELSE IF    '${EXECUTION_MODE}' == '确定执行上次未完成的任务'
        # ========== 确定执行上次未完成任务 ==========
        # 解析 TARGET_CONTACTS 然后执行任务
        
        Log To Console    📋 开始执行：确定执行上次未完成任务
        
        # 1. 安全解析 JSON (使用 $ 符号避免引号转义问题)
        # 格式示例: {"account_id": "wxid_xxxx123", "contacts_info": [{"wxid": "D0071015", "remark_name": "爱吃玉米u", "score": 1, "action": "send", "msg": "你好"}, {"wxid": "ac889670", "remark_name": "A鞋", "score": 4, "action": "delete"}]}
        ${parsed_data}=    Evaluate    json.loads($TARGET_CONTACTS) if isinstance($TARGET_CONTACTS, str) else $TARGET_CONTACTS    json
        
        # 提取 account_id 和 contacts_info
        ${account_id}=    Set Variable    ${parsed_data.get('account_id', '')}
        ${parsed_instructions}=    Set Variable    ${parsed_data.get('contacts_info', [])}
        
        # 如果提供了 account_id，使用它作为 CURRENT_OWNER_ID
        IF    '${account_id}' != ''
            ${CURRENT_OWNER_ID}=    Set Variable    ${account_id}
            Log To Console    ✓ 使用传入的 account_id: ${CURRENT_OWNER_ID}
        END
        
        # 2. 一次性批量更新所有评分（在动作执行前完成，确保后端状态安全）
        Log To Console    📊 批量更新评分，共 ${parsed_instructions.__len__()} 条
        发送联系人数据到后端    ${parsed_instructions}    is_full_sync=False    account_id=${CURRENT_OWNER_ID}
        
        # 初始化后端任务表
        初始化后端任务表    ${parsed_instructions}    account_id=${CURRENT_OWNER_ID}
        
        # 3. 激活微信窗口
        ${window_active}=    查找微信窗口
        IF    not ${window_active}
            Fail    微信窗口未找到，请确认微信已启动
        END

        # 4. 识别当前微信号
        ${current_account}=    识别当前微信号
        IF    ${current_account}
            ${current_wxid}=    Set Variable    ${current_account}[wxid]
            Log To Console    当前微信号信息: 备注名=${current_account}[remark_name], 微信ID=${current_account}[wxid], 地区=${current_account}[area]
            Log To Console    ✓ 当前微信号ID: ${current_wxid}
        ELSE
            Fail    未能识别当前微信号信息，无法继续执行。请确保微信已登录并可见。
        END

        # 5. 对比当前微信号和传入的 account_id
        IF    '${account_id}' != ''
            IF    '${current_wxid}' != '${account_id}'
                Fail    当前登录的微信号(${current_wxid})与传入的account_id(${account_id})不一致，请登录弹窗前的微信
            ELSE
                Log To Console    ✓ 微信号验证通过: ${current_wxid}
            END
        END

        # 6. 打开通讯录
        ${contacts_opened}=    打开通讯录
        IF    not ${contacts_opened}
            Fail    通讯录打开失败，请检查图标配置
        END
        
        # 初始化成功计数器
        ${success_count}=    Set Variable    0
        
        # 7. 遍历执行具体动作（只负责微信端操作）
        FOR    ${item}    IN    @{parsed_instructions}
            ${remark_name}=    Set Variable    ${item.get('remark_name', '')}
            ${wxid}=    Set Variable    ${item['wxid']}
            ${action}=    Set Variable    ${item.get('action', 'none')}
            
            Log To Console    正在处理: ${wxid} | 动作: ${action}
            
            # --- 动作执行分支 ---
            IF    '${action}' == 'delete'
                Log To Console    🚨 执行删除操作: ${remark_name} (微信ID: ${wxid})
                
                # 步骤1: 搜索联系人并确定（进入聊天窗口）
                Log To Console    🔍 步骤1: 搜索联系人并确定...
                ${search_success}=    搜索联系人并确定    ${wxid}    ${remark_name}
                IF    not ${search_success}
                    Log To Console    ✗ 搜索联系人失败: ${wxid}
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=搜索联系人失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤1完成: 成功进入聊天窗口
                
                # 步骤2: 点击右上角更多选项
                Log To Console    🔍 步骤2: 点击右上角更多选项...
                ${more_options_res}=    点击右上角更多选项
                ${more_options_success}=    Set Variable    ${more_options_res}[success]
                IF    not ${more_options_success}
                    Log To Console    ✗ 点击右上角更多选项失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击右上角更多选项失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤2完成: 成功点击右上角更多选项
                
                # 步骤3: 点击用户头像
                Log To Console    🔍 步骤3: 点击用户头像...
                ${avatar_res}=    点击用户头像    remark_name=${remark_name}
                ${avatar_success}=    Set Variable    ${avatar_res}[success]
                ${avatar_position}=    Set Variable    ${avatar_res}[click_position]
                IF    not ${avatar_success}
                    Log To Console    ✗ 点击用户头像失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击用户头像失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤3完成: 成功点击用户头像
                
                # 步骤4: 核对好友信息
                Log To Console    🔍 步骤4: 核对好友信息...
                ${verify_res}=    核对好友信息    expected_remark=${remark_name}    expected_wxid=${wxid}    avatar_position=${avatar_position}
                ${verify_success}=    Set Variable    ${verify_res}[success]
                IF    not ${verify_success}
                    Log To Console    ✗ 好友信息核对失败: ${verify_res}[message]
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=好友信息核对失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤4完成: 好友信息核对成功
                
                # 步骤5: 点击用户信息弹窗更多选项
                Log To Console    🔍 步骤5: 点击用户信息弹窗更多选项...
                ${user_more_res}=    点击用户信息弹窗更多选项    avatar_position=${avatar_position}    verify_result=${verify_res}
                ${user_more_success}=    Set Variable    ${user_more_res}[success]
                ${user_more_position}=    Set Variable    ${user_more_res}[click_position]
                IF    not ${user_more_success}
                    Log To Console    ✗ 点击用户信息弹窗更多选项失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击用户信息弹窗更多选项失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤5完成: 成功点击用户信息弹窗更多选项
                
                # 步骤6: 点击删除联系人按钮
                Log To Console    🔍 步骤6: 点击删除联系人按钮...
                ${delete_btn_res}=    点击删除联系人按钮    more_options_position=${user_more_position}
                ${delete_btn_success}=    Set Variable    ${delete_btn_res}[success]
                IF    not ${delete_btn_success}
                    Log To Console    ✗ 点击删除联系人按钮失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击删除联系人按钮失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤6完成: 成功点击删除联系人按钮
                
                # 步骤7: 点击确认删除按钮
                Log To Console    🔍 步骤7: 点击确认删除按钮...
                ${confirm_res}=    点击确认删除按钮    more_options_position=${user_more_position}
                ${confirm_success}=    Set Variable    ${confirm_res}[success]
                IF    not ${confirm_success}
                    Log To Console    ✗ 点击确认删除按钮失败
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    ${res}=    Create Dictionary
                    ...    owner_id=${CURRENT_OWNER_ID}
                    ...    status=failed
                    ...    message=点击确认删除按钮失败: ${wxid}
                    Log    Return: ${res}
                    CONTINUE
                END
                Log To Console    ✓ 步骤7完成: 成功点击确认删除按钮
                
                # 删除成功，同步到后端为离线
                Log To Console    ✅ 删除操作完成，同步状态到后端...
                ${sync_data}=    Evaluate    [{"wxid": "${wxid}", "is_active": 0}]    json
                发送联系人数据到后端    ${sync_data}    is_full_sync=False    account_id=${CURRENT_OWNER_ID}
                
                # 更新任务进度到后端
                更新任务进度到后端    ${wxid}    status=completed    account_id=${CURRENT_OWNER_ID}
                
                # 增加成功计数
                ${success_count}=    Evaluate    ${success_count} + 1
                
                Log To Console    ✅ 删除成功: ${remark_name} (${wxid})
                ${res}=    Create Dictionary
                ...    owner_id=${CURRENT_OWNER_ID}
                ...    status=success
                ...    message=删除成功: ${wxid}
                Log    Return: ${res}
                CONTINUE    # 删除后不执行后续发信
            ELSE IF    '${action}' == 'send'
                # 优先使用个人 msg，没有则看全局 MSG_TEMPLATE
                ${final_msg}=    Evaluate    $item.get('msg') if $item.get('msg') else '${MSG_TEMPLATE}'    json
                Log To Console    🔍 正在搜索联系人: ${remark_name} (微信ID: ${wxid})
                ${search_success}=    搜索联系人并确定    ${wxid}    ${remark_name}
                IF    ${search_success}
                    Log To Console    ✓ 成功搜索并进入聊天窗口: ${remark_name}
                    # 发送消息
                    IF    '${final_msg}' != '${EMPTY}'
                        ${send_success}=    发送消息    ${final_msg}
                        IF    ${send_success}
                            Log To Console    ✓ 成功发送消息给: ${remark_name}
                            # 更新任务进度到后端
                            更新任务进度到后端    ${wxid}    status=completed    account_id=${CURRENT_OWNER_ID}
                            ${success_count}=    Evaluate    ${success_count} + 1
                        ELSE
                            Log To Console    ✗ 发送消息失败: ${remark_name}
                            更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                        END
                    ELSE
                        Log To Console    ⚠️ 消息内容为空，跳过发送: ${remark_name}
                        更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                    END
                ELSE
                    Log To Console    ✗ 搜索失败: ${remark_name}
                    更新任务进度到后端    ${wxid}    status=failed    account_id=${CURRENT_OWNER_ID}
                END
            END
        END
        
        Log To Console    ✅ 确定执行上次未完成任务完成
        ${res}=    Create Dictionary
        ...    owner_id=${CURRENT_OWNER_ID}
        ...    status=success
        ...    message=确定执行上次未完成任务完成
        ...    total_completed=${success_count}
        Log    Return: ${res}

        # 缩小微信窗口
        缩小应用窗口
    END



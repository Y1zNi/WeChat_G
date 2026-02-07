*** Settings ***
Documentation    微信自动化配置文件
Library           RPA.Desktop
Library           RPA.Images
Library           Collections
Library           DateTime

*** Variables ***
${WECHAT_WINDOW_TITLE}    WeChat
${MESSAGE_CHECK_INTERVAL}    2s
${CLICK_DELAY}    0.5s
${TYPE_INTERVAL}    0.05s
${API_BASE_URL}    http://127.0.0.1:3001
${IMAGE_CONFIDENCE}    0.8
${AUTO_SEND_REPLY}    ${True}    # 是否自动发送接收到的微信消息回复，默认为True




"""Các câu trả lời cố định, không gọi LLM."""

from configs import settings

GREETING_ANSWER = (
    "Chào bạn! Mình là trợ lý tư vấn tuyển sinh của Trường Cao đẳng Công nghệ TP.HCM (HCT). "
    "Bạn có thể hỏi về chỉ tiêu, mã ngành, chương trình học, cơ hội nghề nghiệp hay chính sách "
    "tuyển sinh 2027 của 22 ngành cao đẳng. Bạn đang quan tâm ngành nào?"
)

NO_DATA_ANSWER = (
    "Xin lỗi, dữ liệu hiện tại của mình chưa có thông tin để trả lời câu hỏi này. "
    f"Bạn có thể liên hệ hotline tuyển sinh {settings.ADMISSION_HOTLINE} "
    f"hoặc xem {settings.ADMISSION_CONTACT_URL} để được tư vấn trực tiếp."
)

ERROR_ANSWER = (
    "Xin lỗi, hệ thống đang gặp sự cố khi tạo câu trả lời. "
    f"Bạn vui lòng thử lại sau hoặc gọi hotline {settings.ADMISSION_HOTLINE}."
)

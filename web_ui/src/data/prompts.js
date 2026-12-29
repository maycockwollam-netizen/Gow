// Quick prompt templates for the chat composer (+) menu
export const PROMPT_TEMPLATES = [
        {
          value: 'bugfix',
          label: 'Sửa bug & chạy TestGate',
          text: 'Phân tích nguyên nhân lỗi, đề xuất diff tối thiểu và chạy lại TestGate để xác minh.'
        },
        {
          value: 'refactor',
          label: 'Refactor tối ưu & sạch code',
          text: 'Rà soát đoạn code đính kèm, tách hàm rõ ràng, giảm lặp code và giữ nguyên hành vi cũ.'
        },
        {
          value: 'tests',
          label: 'Viết unit test đầy đủ',
          text: 'Viết bộ unit test bao phủ luồng chính, edge case và error path cho phần thay đổi này.'
        },
        {
          value: 'explain',
          label: 'Giải thích luồng xử lý',
          text: 'Giải thích ngắn gọn kiến trúc, luồng dữ liệu chính và các rủi ro cần lưu ý trong file này.'
        },
      ];

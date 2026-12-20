#include "cetras/core.h"

void ct_bcd_add(u8 *digits, u16 count, u16 place, u16 amount) {
    u16 i = place;
    u16 carry = amount;
    while (carry) {
        u16 sum = (u16)digits[i] + carry;
        carry = 0;
        while (sum >= 10) {
            sum -= 10;
            carry++;
        }
        digits[i] = (u8)sum;
        if (!i) {
            if (carry) {
                for (i = 0; i < count; i++)
                    digits[i] = 9;
            }
            break;
        }
        i--;
    }
}

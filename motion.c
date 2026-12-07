/* Portable C game logic: a bouncing position, independent of UIKit. */
float fusion_position(float time) {
    while (time >= 2.0f) time -= 2.0f;
    return time <= 1.0f ? time : 2.0f - time;
}

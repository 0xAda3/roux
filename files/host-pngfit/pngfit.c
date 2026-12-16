#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <png.h>
#include <sys/stat.h>

static void shrink_axis(const float *src, float *dst, int in_len, int out_len, int channels) {
    const double ratio = (double) in_len / (double) out_len;
    for (int o = 0; o < out_len; ++o) {
        const double start = o * ratio;
        const double end = start + ratio;
        double sum[4] = {0, 0, 0, 0};
        for (int i = (int) floor(start); i < (int) ceil(end) && i < in_len; ++i) {
            double weight = 1.0;
            if (i < start) weight -= start - i;
            if (i + 1 > end) weight -= i + 1 - end;
            for (int c = 0; c < channels; ++c)
                sum[c] += weight * src[(size_t) i * (size_t) channels + (size_t) c];
        }
        for (int c = 0; c < channels; ++c)
            dst[(size_t) o * (size_t) channels + (size_t) c] = (float) (sum[c] / ratio);
    }
}

static int fit(const char *path, int screen_w, int screen_h, double zoom) {
    png_image image;
    memset(&image, 0, sizeof(image));
    image.version = PNG_IMAGE_VERSION;
    if (!png_image_begin_read_from_file(&image, path)) {
        fprintf(stderr, "%s: %s\n", path, image.message);
        return 1;
    }

    const int alpha = (image.format & PNG_FORMAT_FLAG_ALPHA) != 0;
    image.format = alpha ? PNG_FORMAT_RGBA : PNG_FORMAT_RGB;
    const int channels = alpha ? 4 : 3;
    const int w = (int) image.width;
    const int h = (int) image.height;

    const double scale = fmax(screen_w * zoom / w, screen_h * zoom / h);
    if (scale >= 1.0) {
        png_image_free(&image);
        printf("%s: %dx%d kept\n", path, w, h);
        return 0;
    }
    const int nw = (int) ceil(w * scale);
    const int nh = (int) ceil(h * scale);

    png_bytep pixels = malloc(PNG_IMAGE_SIZE(image));
    if (!pixels || !png_image_finish_read(&image, NULL, pixels, 0, NULL)) {
        fprintf(stderr, "%s: %s\n", path, pixels ? image.message : "out of memory");
        free(pixels);
        png_image_free(&image);
        return 1;
    }

    float *src = malloc((size_t) w * (size_t) h * (size_t) channels * sizeof(float));
    float *mid = malloc((size_t) nw * (size_t) h * (size_t) channels * sizeof(float));
    float *col = malloc((size_t) h * (size_t) channels * sizeof(float));
    float *col_out = malloc((size_t) nh * (size_t) channels * sizeof(float));
    png_bytep out = malloc((size_t) nw * (size_t) nh * (size_t) channels);
    if (!src || !mid || !col || !col_out || !out) {
        fprintf(stderr, "%s: out of memory\n", path);
        free(src), free(mid), free(col), free(col_out), free(out), free(pixels);
        return 1;
    }

    for (size_t p = 0; p < (size_t) w * (size_t) h; ++p) {
        const float a = alpha ? pixels[p * 4 + 3] / 255.0f : 1.0f;
        for (int c = 0; c < channels; ++c) {
            const float v = pixels[p * (size_t) channels + (size_t) c];
            src[p * (size_t) channels + (size_t) c] = (alpha && c < 3) ? v * a : v;
        }
    }
    free(pixels);

    for (int y = 0; y < h; ++y)
        shrink_axis(src + (size_t) y * (size_t) w * (size_t) channels, mid + (size_t) y * (size_t) nw * (size_t) channels,
                    w, nw, channels);
    free(src);

    for (int x = 0; x < nw; ++x) {
        for (int y = 0; y < h; ++y)
            for (int c = 0; c < channels; ++c)
                col[(size_t) y * (size_t) channels + (size_t) c] =
                        mid[((size_t) y * (size_t) nw + (size_t) x) * (size_t) channels + (size_t) c];
        shrink_axis(col, col_out, h, nh, channels);
        for (int y = 0; y < nh; ++y) {
            const float a = alpha ? col_out[(size_t) y * 4 + 3] : 255.0f;
            for (int c = 0; c < channels; ++c) {
                float v = col_out[(size_t) y * (size_t) channels + (size_t) c];
                if (alpha && c < 3) v = a > 0.0f ? v * 255.0f / a : 0.0f;
                v = v < 0.0f ? 0.0f : v > 255.0f ? 255.0f : v;
                out[((size_t) y * (size_t) nw + (size_t) x) * (size_t) channels + (size_t) c] = (png_byte) lrintf(v);
            }
        }
    }
    free(mid), free(col), free(col_out);

    char temporary[4096];
    snprintf(temporary, sizeof(temporary), "%s.fit", path);
    png_image result;
    memset(&result, 0, sizeof(result));
    result.version = PNG_IMAGE_VERSION;
    result.width = (png_uint_32) nw;
    result.height = (png_uint_32) nh;
    result.format = alpha ? PNG_FORMAT_RGBA : PNG_FORMAT_RGB;
    const int written = png_image_write_to_file(&result, temporary, 0, out, 0, NULL);
    free(out);
    struct stat original;
    if (written && stat(path, &original) == 0) chmod(temporary, original.st_mode & 07777);
    if (!written || rename(temporary, path) != 0) {
        fprintf(stderr, "%s: %s\n", path, written ? "cannot replace the file" : result.message);
        remove(temporary);
        return 1;
    }
    printf("%s: %dx%d to %dx%d\n", path, w, h, nw, nh);
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "Usage: pngfit WIDTH HEIGHT ZOOM FILE...\n"
                        "Shrinks each PNG in place to the smallest size that still covers WIDTH x HEIGHT times ZOOM.\n");
        return 2;
    }
    const int screen_w = atoi(argv[1]);
    const int screen_h = atoi(argv[2]);
    const double zoom = atof(argv[3]);
    if (screen_w <= 0 || screen_h <= 0 || zoom < 1.0) {
        fprintf(stderr, "pngfit: WIDTH and HEIGHT must be positive and ZOOM at least 1\n");
        return 2;
    }
    int failed = 0;
    for (int i = 4; i < argc; ++i)
        failed |= fit(argv[i], screen_w, screen_h, zoom);
    return failed;
}

// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
// Narrow C layer over the FFmpeg libraries (ADR-0038): open the best video stream of a file, seek
// to a keyframe, decode the next frame, convert it to RGB24 at a reduced size. The Rust side
// (src/ffi.rs) sees only this interface, never FFmpeg's structs. One handle per thread.

#include <libavcodec/avcodec.h>
#include <libavformat/avformat.h>
#include <libavutil/imgutils.h>
#include <libswscale/swscale.h>
#include <stdint.h>
#include <stdlib.h>

/* consecutive undecodable packets before the file counts as broken */
#define MAX_BAD_PACKETS 64

struct usn_video {
    AVFormatContext *fmt;
    AVCodecContext *dec;
    struct SwsContext *sws;
    AVPacket *pkt;
    AVFrame *frame;
    int stream;
    AVRational tb;
    int64_t start;
    int out_w, out_h;
    int sws_w, sws_h, sws_fmt;
    int draining;
    double duration;
    double fps;
};

void usn_video_close(struct usn_video *v) {
    if (!v)
        return;
    sws_freeContext(v->sws);
    av_frame_free(&v->frame);
    av_packet_free(&v->pkt);
    avcodec_free_context(&v->dec);
    avformat_close_input(&v->fmt);
    free(v);
}

/* Fit the display size (sample aspect applied) into max_w x max_h without enlarging; even sides. */
static void fit(int w, int h, AVRational sar, int max_w, int max_h, int *ow, int *oh) {
    double dw = w, dh = h;
    if (sar.num > 0 && sar.den > 0)
        dw = dw * sar.num / sar.den;
    double k = 1.0;
    if (dw > max_w)
        k = (double)max_w / dw;
    if (dh * k > max_h)
        k = (double)max_h / dh;
    *ow = ((int)(dw * k) / 2) * 2;
    *oh = ((int)(dh * k) / 2) * 2;
    if (*ow < 2)
        *ow = 2;
    if (*oh < 2)
        *oh = 2;
}

/* 0: opened; negative: an FFmpeg error or -1 (no video stream / no decoder). */
int usn_video_open(const char *path, int max_w, int max_h, int threads, struct usn_video **out) {
    *out = NULL;
    struct usn_video *v = calloc(1, sizeof *v);
    if (!v)
        return AVERROR(ENOMEM);
    int r = avformat_open_input(&v->fmt, path, NULL, NULL);
    if (r < 0)
        goto fail;
    if ((r = avformat_find_stream_info(v->fmt, NULL)) < 0)
        goto fail;
    const AVCodec *codec = NULL;
    r = av_find_best_stream(v->fmt, AVMEDIA_TYPE_VIDEO, -1, -1, &codec, 0);
    if (r < 0 || !codec) {
        r = r < 0 ? r : -1;
        goto fail;
    }
    v->stream = r;
    AVStream *st = v->fmt->streams[r];
    /* only the video stream is read: audio and everything else is discarded by the demuxer */
    for (unsigned i = 0; i < v->fmt->nb_streams; i++)
        if ((int)i != v->stream)
            v->fmt->streams[i]->discard = AVDISCARD_ALL;
    v->tb = st->time_base;
    v->start = st->start_time == AV_NOPTS_VALUE ? 0 : st->start_time;
    v->duration = st->duration != AV_NOPTS_VALUE ? st->duration * av_q2d(st->time_base)
                  : v->fmt->duration > 0         ? v->fmt->duration / (double)AV_TIME_BASE
                                                 : -1.0;
    AVRational fr = av_guess_frame_rate(v->fmt, st, NULL);
    v->fps = fr.num > 0 && fr.den > 0 ? av_q2d(fr) : 25.0;
    if (!(v->dec = avcodec_alloc_context3(codec))) {
        r = AVERROR(ENOMEM);
        goto fail;
    }
    if ((r = avcodec_parameters_to_context(v->dec, st->codecpar)) < 0)
        goto fail;
    v->dec->thread_count = threads > 0 ? threads : 1;
    v->dec->pkt_timebase = st->time_base;
    if ((r = avcodec_open2(v->dec, codec, NULL)) < 0)
        goto fail;
    if (v->dec->width <= 0 || v->dec->height <= 0) {
        r = -1;
        goto fail;
    }
    fit(v->dec->width, v->dec->height, st->sample_aspect_ratio.num ? st->sample_aspect_ratio : v->dec->sample_aspect_ratio,
        max_w, max_h, &v->out_w, &v->out_h);
    v->pkt = av_packet_alloc();
    v->frame = av_frame_alloc();
    if (!v->pkt || !v->frame) {
        r = AVERROR(ENOMEM);
        goto fail;
    }
    *out = v;
    return 0;
fail:
    usn_video_close(v);
    return r;
}

void usn_video_info(const struct usn_video *v, int *w, int *h, double *duration, double *fps) {
    *w = v->out_w;
    *h = v->out_h;
    *duration = v->duration;
    *fps = v->fps;
}

/* Seek to the keyframe at or before t (seconds from the stream start); the decoder starts over. */
int usn_video_seek(struct usn_video *v, double t) {
    int64_t ts = v->start + (int64_t)(t / av_q2d(v->tb));
    int r = av_seek_frame(v->fmt, v->stream, ts, AVSEEK_FLAG_BACKWARD);
    if (r < 0)
        r = av_seek_frame(v->fmt, v->stream, v->start, AVSEEK_FLAG_BACKWARD);
    avcodec_flush_buffers(v->dec);
    v->draining = 0;
    return r;
}

/* Decode the next frame: 1 and its time (s from the stream start) in *pts, 0 at the end, negative
 * on a broken file. */
int usn_video_next(struct usn_video *v, double *pts) {
    int bad = 0;
    for (;;) {
        int r = avcodec_receive_frame(v->dec, v->frame);
        if (r == 0) {
            int64_t ts = v->frame->best_effort_timestamp;
            if (ts == AV_NOPTS_VALUE)
                ts = v->frame->pts;
            *pts = ts == AV_NOPTS_VALUE ? -1.0 : (ts - v->start) * av_q2d(v->tb);
            return 1;
        }
        if (r == AVERROR_EOF)
            return 0;
        if (r != AVERROR(EAGAIN))
            return r;
        if (v->draining)
            return 0;
        r = av_read_frame(v->fmt, v->pkt);
        if (r == AVERROR_EOF) {
            v->draining = 1;
            avcodec_send_packet(v->dec, NULL);
            continue;
        }
        if (r < 0)
            return r;
        if (v->pkt->stream_index != v->stream) {
            av_packet_unref(v->pkt);
            continue;
        }
        r = avcodec_send_packet(v->dec, v->pkt);
        av_packet_unref(v->pkt);
        if (r < 0 && r != AVERROR(EAGAIN)) {
            if (++bad > MAX_BAD_PACKETS)
                return r;
        } else {
            bad = 0;
        }
    }
}

/* Convert the frame of the last usn_video_next to RGB24, out_w x out_h, rows of `stride` bytes. */
int usn_video_convert(struct usn_video *v, uint8_t *rgb, int stride) {
    AVFrame *f = v->frame;
    if (!v->sws || v->sws_w != f->width || v->sws_h != f->height || v->sws_fmt != f->format) {
        sws_freeContext(v->sws);
        v->sws = sws_getContext(f->width, f->height, f->format, v->out_w, v->out_h, AV_PIX_FMT_RGB24,
                                SWS_FAST_BILINEAR, NULL, NULL, NULL);
        if (!v->sws)
            return -1;
        v->sws_w = f->width;
        v->sws_h = f->height;
        v->sws_fmt = f->format;
    }
    uint8_t *dst[4] = {rgb, NULL, NULL, NULL};
    int lines[4] = {stride, 0, 0, 0};
    int r = sws_scale(v->sws, (const uint8_t *const *)f->data, f->linesize, 0, f->height, dst, lines);
    return r == v->out_h ? 0 : -1;
}

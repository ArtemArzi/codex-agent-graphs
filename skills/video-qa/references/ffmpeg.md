# Команды для проверки экспорта

Подставь точный путь из задачи в `video_file`. Сначала сверь оба потока с брифом, затем полностью декодируй. Выход в `null` сохраняет исходный файл.

```sh
ffprobe -v error -show_entries format=duration,size:stream=codec_type,codec_name,width,height,avg_frame_rate,pix_fmt -of json "$video_file"
ffmpeg -hide_banner -v error -xerror -i "$video_file" -map 0:v:0 -map '0:a?' -f null -
```

При необходимости проверь заподозренный участок. Детекторы возвращают кандидатов на визуальный или звуковой осмотр.

```sh
ffmpeg -hide_banner -nostats -i "$video_file" -an -vf 'blackdetect=d=0.15:pix_th=0.10,freezedetect=n=-60dB:d=2' -f null -
ffmpeg -hide_banner -nostats -i "$video_file" -vn -af 'ebur128=peak=true,silencedetect=noise=-40dB:d=1.5' -f null -
```

Команду звука запускай при наличии дорожки. Для сознательно чёрного кадра, неподвижных титров и тихого перехода сверяй тайминг с планом. Измеренный пик и длительность помогают сверить экспорт; соответствие тембра, произношения и пауз проверяй прослушиванием. Моменты с титрами и переходами выбирай по таймлайну. При необходимости сохрани выбранные кадры во временной папке задачи и просмотри их вместе.

[Фильтры FFmpeg](https://ffmpeg.org/ffmpeg-filters.html), [формат ffprobe](https://ffmpeg.org/ffprobe.html).

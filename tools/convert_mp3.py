import av

with av.open('/tmp/answer-audio.wav') as source, av.open('/tmp/answer-test.mp3', 'w') as destination:
    stream = destination.add_stream('libmp3lame', rate=16000)
    stream.layout = 'mono'
    resampler = av.AudioResampler(format='fltp', layout='mono', rate=16000)
    for frame in source.decode(audio=0):
        for converted in resampler.resample(frame):
            for packet in stream.encode(converted):
                destination.mux(packet)
    for converted in resampler.resample(None):
        for packet in stream.encode(converted):
            destination.mux(packet)
    for packet in stream.encode(None):
        destination.mux(packet)
print('Prepared real MP3 acceptance fixture.')

"""Feed synthetic MPEG-TS through the real pipeline. No camera access."""
import asyncio, importlib.util, subprocess
from contextlib import aclosing
from pathlib import Path
spec=importlib.util.spec_from_file_location('stream',Path(__file__).parent/'custom_components/tapo_playback/stream.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
async def test():
    synthetic=subprocess.check_output(['ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc2=size=480x270:rate=15','-t','5','-vcodec','libx264','-preset','ultrafast','-g','15','-f','mpegts','pipe:1'])
    async def packets():
        for n in range(0,len(synthetic),1316):
            yield synthetic[n:n+1316]
    for transcode in (False,True):
        data=b''.join([x async for x in module.remux(packets(),3,transcode)])
        assert b'avcC' in data and b'moof' in data and b'mdat' in data
        out=subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=duration,codec_name','-of','csv=p=0','pipe:0'],input=data)
        print(transcode,len(data),out)
        if not transcode and __name__=='__main__' and __import__('os').getenv('SYNTHETIC_MEDIA'):
            Path('/tmp/test-fragment.mp4').write_bytes(data)
    async with aclosing(module.remux(packets(),4)) as source:
        await anext(source)
    print("Early close passed")
if __name__=='__main__':
    asyncio.run(asyncio.wait_for(test(),20))

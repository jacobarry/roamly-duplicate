from datetime import datetime

def cache_buster(request):
    return {'timestamp': datetime.now().timestamp()}

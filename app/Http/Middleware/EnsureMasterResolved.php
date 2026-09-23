<?php

namespace App\Http\Middleware;

use App\Models\Master;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

class EnsureMasterResolved
{
    public function handle(Request $request, Closure $next): Response
    {
        if (!$request->attributes->get('current_master') instanceof Master) {
            return response()->json(['message' => 'Мастер не определён'], 401);
        }

        return $next($request);
    }
}
